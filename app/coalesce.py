"""Deduplicate identical concurrent requests without retaining their responses."""
import asyncio
from collections.abc import Callable, Awaitable
from typing import TypeVar

T = TypeVar("T")

class SingleFlight:
    def __init__(self, limit: int = 32):
        self.pending: dict[str, asyncio.Task] = {}
        self.limit = limit

    async def run(self, key: str, work: Callable[[], Awaitable[T]]) -> tuple[T, bool]:
        task = self.pending.get(key)
        shared = task is not None
        if task is None:
            if len(self.pending) >= self.limit:
                raise OverflowError("Too many distinct requests")
            task = asyncio.create_task(work())
            self.pending[key] = task
            def cleanup(done: asyncio.Task):
                if self.pending.get(key) is done:
                    self.pending.pop(key, None)
                if not done.cancelled():
                    done.exception()
            task.add_done_callback(cleanup)
        # A disconnected caller must not cancel another caller's active request.
        return await asyncio.shield(task), shared
