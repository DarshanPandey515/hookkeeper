import asyncio
import signal

from django.core.management.base import BaseCommand

from backend.configuration.runtime import run_worker


class Command(BaseCommand):
    def handle(self, *args: object, **options: object) -> None:
        asyncio.run(self.run())

    async def run(self) -> None:
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        loop.add_signal_handler(signal.SIGTERM, stop.set)
        loop.add_signal_handler(signal.SIGINT, stop.set)
        await run_worker(stop)
