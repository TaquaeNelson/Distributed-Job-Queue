"""Redis-backed job state machine. All multi-key state changes are atomic."""
import json
import os
import uuid
from redis.asyncio import Redis

PREFIX = "dj:"
# Redis server time avoids disagreements between worker clocks.
# A single Lua script serializes transitions across independent workers.
SCRIPT = """
local p=KEYS[1]
local op=ARGV[1]
local id=ARGV[2]
local arg=ARGV[3]
local token=ARGV[4]
local t=redis.call('TIME')
local now=tonumber(t[1])+tonumber(t[2])/1000000
local function key(i) return p..'job:'..i end
local function save(j) redis.call('SET',key(j.id),cjson.encode(j)) end
local function ready(j)
  j.status='queued'
  j.token=nil
  local seq=redis.call('INCR',p..'seq')
  -- Priority first, then FIFO within each priority.
  j.member=string.format('%020d',seq)..':'..j.id
  redis.call('ZADD',p..'ready',-j.priority,j.member)
  save(j)
end
local function fail(j,reason)
  redis.call('ZREM',p..'running',j.id)
  j.error=reason
  j.token=nil
  if j.attempts < j.max_attempts then
    j.status='retrying'
    local delay=math.min(60,2^(j.attempts-1))
    redis.call('ZADD',p..'delayed',now+delay,j.id)
  else
    j.status='dead'
    redis.call('ZADD',p..'dead',now,j.id)
  end
  save(j)
end
if op=='submit' then
  local j=cjson.decode(arg)
  j.created_at=now
  ready(j)
  return cjson.encode(j)
end
if op=='claim' then
  -- Recover expired reservations. Delivery is at least once, not exactly once.
  for _,i in ipairs(redis.call('ZRANGEBYSCORE',p..'running','-inf',now,'LIMIT',0,100)) do
    local j=cjson.decode(redis.call('GET',key(i)))
    fail(j,'worker lease expired')
  end
  for _,i in ipairs(redis.call('ZRANGEBYSCORE',p..'delayed','-inf',now,'LIMIT',0,100)) do
    redis.call('ZREM',p..'delayed',i)
    ready(cjson.decode(redis.call('GET',key(i))))
  end
  local item=redis.call('ZPOPMIN',p..'ready',1)
  if #item==0 then return nil end
  local i=string.sub(item[1],22)
  local j=cjson.decode(redis.call('GET',key(i)))
  j.status='running'
  j.attempts=j.attempts+1
  j.token=token
  redis.call('ZADD',p..'running',now+tonumber(arg),i)
  save(j)
  return cjson.encode(j)
end
local raw=redis.call('GET',key(id))
if not raw then return nil end
local j=cjson.decode(raw)
-- Fencing token prevents a stale worker from overwriting a newer attempt.
if j.status~='running' or j.token~=token then return nil end
local expiry=redis.call('ZSCORE',p..'running',id)
if not expiry or tonumber(expiry)<=now then return nil end
if op=='renew' then
  redis.call('ZADD',p..'running',now+tonumber(arg),id)
elseif op=='complete' then
  redis.call('ZREM',p..'running',id)
  j.status='succeeded'
  j.result=cjson.decode(arg)
  j.error=nil
  j.token=nil
  save(j)
  redis.call('INCR',p..'succeeded')
elseif op=='fail' then
  fail(j,arg)
else return nil end
return cjson.encode(j)
"""

class Queue:
    def __init__(self, redis=None, prefix=PREFIX):
        self.redis = redis or Redis.from_url(
            os.getenv("REDIS_URL", "redis://localhost:6379/0"), decode_responses=True)
        self.prefix = prefix

    async def transition(self, op, id="", arg="", token=""):
        result = await self.redis.eval(SCRIPT, 1, self.prefix, op, id, arg, token)
        return json.loads(result) if result else None

    async def submit(self, task, payload, priority=0, max_attempts=3):
        job = dict(id=uuid.uuid4().hex, task=task, payload=payload,
                   priority=priority, max_attempts=max_attempts, attempts=0)
        return await self.transition("submit", arg=json.dumps(job))

    async def claim(self, lease=30):
        return await self.transition("claim", arg=str(lease), token=uuid.uuid4().hex)

    async def get(self, id):
        raw = await self.redis.get(self.prefix + "job:" + id)
        return json.loads(raw) if raw else None

    async def metrics(self):
        names = ["ready", "running", "delayed", "dead"]
        async with self.redis.pipeline(transaction=True) as pipe:
            for name in names:
                pipe.zcard(self.prefix + name)
            pipe.get(self.prefix + "succeeded")
            values = await pipe.execute()
        return dict(zip(names + ["succeeded"], [int(v or 0) for v in values]))
