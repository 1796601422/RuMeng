import asyncio

from channels.qq_channel import QQOfficialClient, load_qq_config
from proactive import ProactivePusher
from scheduler import TaskScheduler


async def main_async() -> None:
    config = load_qq_config()
    client = QQOfficialClient(config)

    async def start_bot() -> None:
        await client.start(appid=config.app_id, secret=config.app_secret)

    scheduler = TaskScheduler(
        client.runtime.tasks,
        run_instruction=client.runtime.agent.chat,
        send_text=client.send_bound_private_text,
    )
    proactive = ProactivePusher(
        client.runtime.agent,
        client.runtime.memory,
        send_text=client.send_bound_private_text,
    )

    try:
        await asyncio.gather(
            start_bot(),
            scheduler.loop(interval_seconds=10),
            proactive.loop(interval_seconds=3600),
        )
    finally:
        await client.close()


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
