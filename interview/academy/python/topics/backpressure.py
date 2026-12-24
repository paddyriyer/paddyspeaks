"""PY-17: many concurrent requests, a bounded queue, and a checkpoint that never skips a gap."""
import asyncio


class Frontier:
    """Work finishes out of order. The safe checkpoint is the end of the unbroken run of finished offsets."""
    def __init__(self, start=0): self.next, self.done = start, set()

    def finish(self, offset):
        self.done.add(offset)
        while self.next in self.done:
            self.done.remove(self.next)
            self.next += 1
        return self.next                         # everything below this is finished


async def pipeline(source, fetch, write, workers=8, queue_size=16):
    """The bounded queue is the backpressure: when workers fall behind, `put` waits and reading stops."""
    queue, frontier, stats = asyncio.Queue(maxsize=queue_size), Frontier(), {"queued": 0, "running": 0}
    running = 0

    async def produce():
        async for offset, item in source:
            await queue.put((offset, item))
            stats["queued"] = max(stats["queued"], queue.qsize())
        for _ in range(workers):
            await queue.put(None)

    async def work():
        nonlocal running
        while (job := await queue.get()) is not None:
            offset, item = job
            running += 1
            stats["running"] = max(stats["running"], running)
            try:
                await write(offset, await fetch(item))
                stats["checkpoint"] = frontier.finish(offset)
            finally:
                running -= 1

    try:
        async with asyncio.TaskGroup() as group:     # one failure cancels the rest; nothing is left running
            group.create_task(produce())
            for _ in range(workers):
                group.create_task(work())
    except* Exception as errors:
        stats["error"] = repr(errors.exceptions[0])
    stats["checkpoint"] = frontier.next
    return stats
