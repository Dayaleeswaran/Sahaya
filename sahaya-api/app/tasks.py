import asyncio
from collections.abc import Coroutine
from typing import Any

from loguru import logger


class BackgroundTasks:
    """Own channel work for the app's lifetime and report failed tasks."""

    def __init__(self):
        self._tasks: set[asyncio.Task] = set()
        self._closing = False

    def start(self, work: Coroutine[Any, Any, Any], *, service: str, name: str) -> asyncio.Task | None:
        if self._closing:
            work.close()
            return
        task = asyncio.create_task(work, name=name)
        self._tasks.add(task)

        def on_done(done: asyncio.Task):
            self._tasks.discard(done)
            if not done.cancelled() and (error := done.exception()):
                logger.bind(service=service).error("{} failed ({})", name, type(error).__name__)

        task.add_done_callback(on_done)
        return task

    async def close(self):
        self._closing = True
        tasks = tuple(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
