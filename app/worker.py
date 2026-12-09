"""Independent worker process; scale by running additional replicas."""
import asyncio
import json
import logging
from app.queue import Queue

log = logging.getLogger(__name__)

async def execute(job):
    # Only registered tasks run; never execute arbitrary user-provided code.
    if job["task"] == "sum":
        return sum(job["payload"]["numbers"])
    if job["task"] == "echo":
        return job["payload"]
    raise ValueError("Demonstration failure")

async def heartbeat(queue, job):
    while True:
        await asyncio.sleep(10)
        if not await queue.transition("renew", job["id"], "30", job["token"]):
            return

async def run_one(queue):
    job = await queue.claim()
    if not job:
        return False
    pulse = asyncio.create_task(heartbeat(queue, job))
    try:
        try:
            result = await execute(job)
            encoded = json.dumps(result, allow_nan=False)
        except Exception as exc:
            await queue.transition("fail", job["id"], str(exc)[:500], job["token"])
        else:
            await queue.transition("complete", job["id"], encoded, job["token"])
    finally:
        pulse.cancel()
        await asyncio.gather(pulse, return_exceptions=True)
    return True

async def main():
    queue = Queue()
    try:
        while True:
            try:
                if not await run_one(queue):
                    await asyncio.sleep(0.2)
            except Exception:
                log.exception("Worker operation failed; retrying")
                await asyncio.sleep(1)
    finally:
        await queue.redis.aclose()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
