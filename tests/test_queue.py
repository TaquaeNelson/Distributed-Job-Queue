import asyncio
import json
import uuid
import pytest
import pytest_asyncio
from app.queue import Queue
from app.worker import run_one

@pytest_asyncio.fixture
async def queue():
    q = Queue(prefix="test:" + uuid.uuid4().hex + ":")
    try:
        yield q
    finally:
        keys = [k async for k in q.redis.scan_iter(q.prefix + "*")]
        if keys:
            await q.redis.delete(*keys)
        await q.redis.aclose()

@pytest.mark.asyncio
async def test_priority_fifo_and_concurrent_claims(queue):
    low = await queue.submit("echo", {}, 0)
    high = await queue.submit("echo", {}, 10)
    second = await queue.submit("echo", {}, 10)
    assert (await queue.claim())["id"] == high["id"]
    assert (await queue.claim())["id"] == second["id"]
    claims = await asyncio.gather(*(queue.claim() for _ in range(8)))
    assert [j["id"] for j in claims if j] == [low["id"]]

@pytest.mark.asyncio
async def test_success(queue):
    j = await queue.submit("sum", {"numbers":[2,3]})
    assert await run_one(queue)
    assert (await queue.get(j["id"]))["result"] == 5
    assert (await queue.metrics())["succeeded"] == 1

@pytest.mark.asyncio
async def test_retry_and_dead_letter(queue):
    j = await queue.submit("fail", {}, max_attempts=2)
    await run_one(queue)
    assert (await queue.get(j["id"]))["status"] == "retrying"
    assert await queue.claim() is None
    await asyncio.sleep(1.1)
    await run_one(queue)
    assert (await queue.get(j["id"]))["status"] == "dead"
    assert (await queue.metrics())["dead"] == 1

@pytest.mark.asyncio
async def test_expired_lease_and_stale_token(queue):
    j = await queue.submit("echo", {}, max_attempts=2)
    old = await queue.claim(lease=0.05)
    await asyncio.sleep(0.1)
    assert await queue.transition("complete", j["id"], "null", old["token"]) is None
    assert await queue.claim() is None
    await asyncio.sleep(1.1)
    new = await queue.claim()
    assert new["id"] == j["id"]
    assert new["token"] != old["token"]
    assert await queue.transition("complete", j["id"], "null", old["token"]) is None
    assert await queue.transition("complete", j["id"], json.dumps({"ok":True}), new["token"])
