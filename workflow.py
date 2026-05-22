import json
from dataclasses import dataclass
from typing import Any, Callable

from tools import ToolRegistry


ROUTER_PROMPT = """你是任务路由器，只判断任务类型，不回答用户问题。

分类：
- simple_chat：不需要工具，直接回答即可。
- simple_tool：需要 5 次工具调用以下或单步操作即可完成。
- complex_task：需要多步推理、多次工具调用、读写文件、调试、验证、跨文件分析、长期运行、或可能失败重试。

如果不确定，倾向 complex_task。
只输出 JSON。"""


ROUTER_PROMPT += "\n\n硬规则：如果用户明确要求走复杂任务路径、用复杂任务、按复杂任务执行或包含 complex_task，必须输出 complex_task。"


PLAN_PROMPT = """你是复杂任务规划器。请把用户目标拆成 3-5 个可直接执行的步骤。
步骤必须直接产出用户要的结果。
不要生成“明确需求”“设计方案”“规划输出格式”“验证完整性”“最终输出结果”这类元步骤。
不要要求用户补充信息，除非原始目标完全无法执行。
如果用户要写文件、查询不同信息源、再汇总，优先按产物或信息源分步。
只输出 JSON，格式如下：
{
  "goal": "用户目标",
  "steps": [
    {
      "id": "step_1",
      "title": "步骤标题",
      "instruction": "当前步骤具体要完成什么"
    }
  ]
}"""


STEP_PROMPT_TEMPLATE = """你正在执行复杂任务中的一个步骤。
总目标：{goal}
已完成步骤：
{completed_steps}
当前步骤：{step_id} - {title}
当前步骤要求：{instruction}

你只能围绕当前步骤调用工具或给出结论。
总目标只是背景，不是现在执行后续步骤的授权。
如果需要工具，先调用最少量工具；如果不需要工具，直接完成当前步骤。
当前步骤满足后立即停止，必须输出 done JSON，不要做后续步骤、额外美化、重复验证或跨步骤工作。
结束当前步骤时可以直接输出 JSON：
{{
  "status": "done" 或 "blocked",
  "summary": "本步骤完成了什么",
  "blocker": "如果 blocked，说明原因；否则为空字符串"
}}"""


STEP_STATUS_PROMPT = """现在只判断当前步骤是否完成，不要再调用工具。
只输出 JSON：
{
  "status": "done" 或 "blocked",
  "summary": "本步骤完成了什么",
  "blocker": "如果 blocked，说明原因；否则为空字符串"
}"""


FINAL_PROMPT = """请基于以下复杂任务执行记录，给用户一个简洁的最终回复。
说明已完成的关键步骤和最终结果。"""


class WorkflowError(RuntimeError):
    pass


@dataclass
class PlanStep:
    id: str
    title: str
    instruction: str
    status: str = "pending"
    result: str = ""


@dataclass
class TaskPlan:
    goal: str
    steps: list[PlanStep]


class WorkflowEngine:
    def __init__(
        self,
        build_messages: Callable[[str], list[dict[str, Any]]],
        chat_completion: Callable[[list[dict[str, Any]], list[dict[str, Any]] | None, str], dict[str, Any]],
        tools: ToolRegistry,
        parse_json_object: Callable[[str], dict[str, Any]],
    ):
        self.build_messages = build_messages
        self.chat_completion = chat_completion
        self.tools = tools
        self.parse_json_object = parse_json_object

    def run(self, user_input: str) -> str:
        plan = self._create_plan(user_input)
        for step in plan.steps:
            result = self._run_step(user_input, plan, step)
            step.status = result["status"]
            step.result = result["summary"]
            if step.status == "blocked":
                return self._blocked_response(plan, step, result["blocker"])
        return self._final_response(plan)

    def _create_plan(self, user_input: str) -> TaskPlan:
        response = self.chat_completion(
            [
                {"role": "system", "content": PLAN_PROMPT},
                {"role": "user", "content": user_input},
            ],
            None,
            "workflow_plan",
        )
        payload = self.parse_json_object(self._assistant_content(response))
        steps = payload.get("steps")
        if not isinstance(steps, list) or not 3 <= len(steps) <= 8:
            raise WorkflowError("complex task plan must contain 3-8 steps")

        parsed_steps: list[PlanStep] = []
        for index, raw_step in enumerate(steps, start=1):
            if not isinstance(raw_step, dict):
                raise WorkflowError("plan step must be an object")
            parsed_steps.append(
                PlanStep(
                    id=str(raw_step.get("id") or f"step_{index}"),
                    title=self._required_text(raw_step, "title"),
                    instruction=self._required_text(raw_step, "instruction"),
                )
            )
        return TaskPlan(goal=self._required_text(payload, "goal"), steps=parsed_steps)

    def _run_step(self, user_input: str, plan: TaskPlan, step: PlanStep) -> dict[str, str]:
        messages = self.build_messages(step.instruction)
        completed_steps = "\n".join(
            f"- {item.id} {item.title}: {item.result}" for item in plan.steps if item.status == "done"
        )
        messages.append(
            {
                "role": "system",
                "content": STEP_PROMPT_TEMPLATE.format(
                    goal=plan.goal,
                    completed_steps=completed_steps or "- 暂无",
                    step_id=step.id,
                    title=step.title,
                    instruction=step.instruction,
                ),
            }
        )
        response = self.chat_completion(messages, self.tools.schemas(), f"workflow_step_{step.id}")
        assistant_message = response["choices"][0]["message"]
        messages.append(assistant_message)

        for _ in range(5):
            tool_calls = assistant_message.get("tool_calls") or []
            if not tool_calls:
                break
            for tool_call in tool_calls:
                function = tool_call.get("function", {})
                name = function.get("name", "")
                arguments = self.parse_json_object(function.get("arguments", "{}"))
                result = self.tools.run(name, arguments)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.get("id"),
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )
            messages.append(
                {
                    "role": "system",
                    "content": (
                        "只检查当前步骤是否已经满足。若已满足，立即输出 done JSON，"
                        "不要执行计划中的后续步骤，也不要继续调用工具；"
                        "只有当前步骤仍缺少必要结果时才继续。"
                    ),
                }
            )
            response = self.chat_completion(messages, self.tools.schemas(), f"workflow_step_{step.id}_followup")
            assistant_message = response["choices"][0]["message"]
            messages.append(assistant_message)

        if assistant_message.get("tool_calls"):
            return {
                "status": "blocked",
                "summary": "当前步骤达到工具调用轮数上限，仍有未完成的工具调用。",
                "blocker": "工具调用轮数超过 5 轮，已停止以避免长时间等待。",
            }

        payload = self._step_status_payload(messages, assistant_message, step)
        status = str(payload.get("status", "")).strip()
        summary = str(payload.get("summary", "")).strip()
        blocker = str(payload.get("blocker", "")).strip()
        if status not in {"done", "blocked"} or not summary:
            raise WorkflowError("step result must include status done/blocked and summary")
        return {"status": status, "summary": summary, "blocker": blocker}

    def _step_status_payload(
        self,
        messages: list[dict[str, Any]],
        assistant_message: dict[str, Any],
        step: PlanStep,
    ) -> dict[str, Any]:
        content = str(assistant_message.get("content") or "").strip()
        if content:
            try:
                return self.parse_json_object(content)
            except ValueError:
                pass

        status_messages = [
            *messages,
            {"role": "system", "content": STEP_STATUS_PROMPT},
        ]
        response = self.chat_completion(status_messages, None, f"workflow_step_{step.id}_status")
        try:
            return self.parse_json_object(self._assistant_content(response))
        except ValueError as exc:
            if content and any(message.get("role") == "tool" for message in messages):
                return {
                    "status": "done",
                    "summary": content[:600],
                    "blocker": "",
                }
            return {
                "status": "blocked",
                "summary": "模型未返回合法的步骤状态。",
                "blocker": f"步骤状态 JSON 解析失败：{exc}",
            }

    def _blocked_response(self, plan: TaskPlan, step: PlanStep, blocker: str) -> str:
        completed = "\n".join(
            f"- {item.id}: {item.result}" for item in plan.steps if item.status == "done"
        )
        blocked_text = (
            f"任务在 {step.id} - {step.title} 卡住了。\n\n"
            f"原因：{blocker or step.result}\n\n"
            f"已完成步骤：\n{completed or '- 暂无'}"
        )
        return f"{self._plan_text(plan)}\n\n{blocked_text}"

    def _final_response(self, plan: TaskPlan) -> str:
        execution_log = "\n".join(f"- {step.id} {step.title}: {step.result}" for step in plan.steps)
        response = self.chat_completion(
            [
                {"role": "system", "content": FINAL_PROMPT},
                {"role": "user", "content": f"目标：{plan.goal}\n\n执行记录：\n{execution_log}"},
            ],
            None,
            "workflow_final",
        )
        final_content = self._assistant_content(response).strip()
        return f"{self._plan_text(plan)}\n\n{final_content}".strip()

    def _plan_text(self, plan: TaskPlan) -> str:
        lines = ["任务规划："]
        for index, step in enumerate(plan.steps, start=1):
            lines.append(f"{index}. {step.title} - {step.instruction}")
        return "\n".join(lines)

    def _assistant_content(self, response: dict[str, Any]) -> str:
        return str(response["choices"][0]["message"].get("content") or "")

    def _required_text(self, payload: dict[str, Any], key: str) -> str:
        value = str(payload.get(key, "")).strip()
        if not value:
            raise WorkflowError(f"missing required field: {key}")
        return value
