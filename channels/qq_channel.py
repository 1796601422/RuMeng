import asyncio
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import botpy
from botpy.message import C2CMessage

from agent import ModelError
from runtime import create_runtime


CONFIG_PATH = Path("qq_config.json")
MAX_QQ_MESSAGE_CHARS = 1500


@dataclass(frozen=True)
class QQOfficialConfig:
    app_id: str
    app_secret: str
    allowed_user_ids: set[str]
    allowed_user_openids: set[str]
    bootstrap_first_user: bool
    reply_prefix: str = ""


def load_qq_config(path: Path = CONFIG_PATH) -> QQOfficialConfig:
    if not path.exists():
        raise FileNotFoundError(f"missing QQ config: {path}. Copy qq_config.example.json to qq_config.json first.")

    payload = json.loads(path.read_text(encoding="utf-8"))
    app_id = str(payload.get("app_id") or payload.get("bot_self_id") or "").strip()
    app_secret = str(payload.get("app_secret") or payload.get("access_token") or "").strip()
    if not app_id or not app_secret:
        raise ValueError("qq_config.json must contain app_id and app_secret")

    return QQOfficialConfig(
        app_id=app_id,
        app_secret=app_secret,
        allowed_user_ids={str(value) for value in payload.get("allowed_user_ids", [])},
        allowed_user_openids={str(value) for value in payload.get("allowed_user_openids", [])},
        bootstrap_first_user=bool(payload.get("bootstrap_first_user", True)),
        reply_prefix=str(payload.get("reply_prefix", "")),
    )


def save_allowed_openid(openid: str, path: Path = CONFIG_PATH) -> None:
    payload = json.loads(path.read_text(encoding="utf-8"))
    openids = [str(value) for value in payload.get("allowed_user_openids", [])]
    if openid not in openids:
        openids.append(openid)
    payload["allowed_user_openids"] = openids
    payload["bootstrap_first_user"] = False
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def is_allowed_openid(openid: str, config: QQOfficialConfig) -> bool:
    if openid in config.allowed_user_openids:
        return True
    return config.bootstrap_first_user and not config.allowed_user_openids


def extract_plain_text(message: Any) -> str:
    return str(getattr(message, "content", "") or "").strip()


def split_message(text: str, max_chars: int = MAX_QQ_MESSAGE_CHARS) -> list[str]:
    normalized = text.strip()
    if not normalized:
        return []
    return [normalized[index : index + max_chars] for index in range(0, len(normalized), max_chars)]


class QQOfficialClient(botpy.Client):
    def __init__(self, config: QQOfficialConfig, config_path: Path = CONFIG_PATH):
        intents = botpy.Intents(public_messages=True)
        super().__init__(intents=intents)
        self.config = config
        self.config_path = config_path
        self.runtime = create_runtime()
        self._lock = asyncio.Lock()
        self._bound_openid: str | None = next(iter(config.allowed_user_openids), None)

    async def on_ready(self) -> None:
        print(f"QQ official channel ready: {self.robot.name} ({self.robot.id})")
        if not self.config.allowed_user_openids and self.config.bootstrap_first_user:
            print("QQ official channel is waiting to bind the first C2C sender openid.")

    async def on_c2c_message_create(self, message: C2CMessage) -> None:
        openid = str(message.author.user_openid or "")
        text = extract_plain_text(message)
        if not openid or not text:
            return
        if not is_allowed_openid(openid, self.config):
            return

        if openid not in self.config.allowed_user_openids and self.config.bootstrap_first_user:
            save_allowed_openid(openid, self.config_path)
            self.config = load_qq_config(self.config_path)
            self._bound_openid = openid
            print(f"Bound QQ official C2C openid: {openid}")

        async with self._lock:
            try:
                reply = await asyncio.to_thread(self.runtime.agent.chat, text)
            except ModelError as exc:
                reply = f"模型调用失败：{exc}"
            except Exception as exc:
                reply = f"处理消息失败：{exc}"

        for index, part in enumerate(split_message(f"{self.config.reply_prefix}{reply}"), start=1):
            await message.reply(content=part, msg_seq=index)

    async def send_bound_private_text(self, text: str) -> None:
        openid = self._bound_openid or next(iter(self.config.allowed_user_openids), None)
        if not openid:
            print("QQ official channel has no bound openid yet; skip proactive message.")
            return
        for index, part in enumerate(split_message(f"{self.config.reply_prefix}{text}"), start=1):
            await self.api.post_c2c_message(openid=openid, content=part, msg_seq=str(index))

    async def close(self) -> None:
        self.runtime.close()
        await super().close()


def main() -> None:
    config = load_qq_config()
    client = QQOfficialClient(config)
    client.run(appid=config.app_id, secret=config.app_secret)


if __name__ == "__main__":
    main()
