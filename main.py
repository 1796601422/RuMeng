from agent import ModelError
from runtime import create_runtime


def main() -> None:
    runtime = create_runtime()
    memory = runtime.memory
    agent = runtime.agent

    print("情感 Agent 已启动。输入 /exit 退出，输入 /memories 查看 memory2.db。")
    try:
        while True:
            try:
                user_input = input("\n你：").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n已退出。")
                break

            if not user_input:
                continue
            if user_input == "/exit":
                print("已退出。")
                break
            if user_input == "/memories":
                for memory_item in memory.list():
                    print(f"[{memory_item.id}] {memory_item.kind}: {memory_item.content}")
                continue

            try:
                reply = agent.chat(user_input)
            except ModelError as exc:
                print(f"模型调用失败：{exc}")
                continue
            print(f"\nAgent：{reply}")
    finally:
        runtime.close()


if __name__ == "__main__":
    main()
