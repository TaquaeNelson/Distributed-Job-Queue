from contextlib import asynccontextmanager
from typing import Literal
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from app.queue import Queue

@asynccontextmanager
async def lifespan(app):
    app.state.queue = Queue()
    yield
    await app.state.queue.redis.aclose()

app = FastAPI(title="Distributed Job Queue", lifespan=lifespan)

STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")

@app.get("/", include_in_schema=False)
async def dashboard():
    return FileResponse(STATIC / "index.html")

class Submission(BaseModel):
    task: Literal["sum", "echo", "fail"]
    payload: dict = Field(default_factory=dict)
    priority: int = Field(0, ge=0, le=10)
    max_attempts: int = Field(3, ge=1, le=5)

def public(job):
    # Internal reservation tokens are never exposed to API consumers.
    return {k:v for k,v in job.items() if k not in ("token", "member")}

@app.post("/jobs", status_code=202)
async def submit(body: Submission):
    return public(await app.state.queue.submit(**body.model_dump()))

@app.get("/jobs/{job_id}")
async def status(job_id: str):
    job = await app.state.queue.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return public(job)

@app.get("/metrics")
async def metrics():
    return await app.state.queue.metrics()

@app.get("/health")
async def health():
    await app.state.queue.redis.ping()
    return {"status":"ok"}
