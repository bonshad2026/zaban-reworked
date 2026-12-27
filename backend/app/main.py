from contextlib import asynccontextmanager
import threading
import os
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from .api import router, seed_demo
from . import ai, evaluation, tts
from .db import initialize
from .speech import recover_interrupted, run


class HealthResponse(BaseModel):
    status: Literal["ok"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize()
    seed_demo()
    ai.recover()
    tts.recover()
    evaluation.recover()
    stop = threading.Event()
    threading.Thread(target=ai.run, args=(stop,), name="ai-replies", daemon=True).start()
    threading.Thread(target=tts.run, args=(stop,), name="reply-speech", daemon=True).start()
    threading.Thread(target=evaluation.run, args=(stop,), name="conversation-evaluations", daemon=True).start()
    if os.getenv("ZABAN_INLINE_TRANSCRIPTION", "1") == "1":
        recover_interrupted()
        threading.Thread(target=run, args=(stop,), name="speech", daemon=True).start()
    try:
        yield
    finally:
        stop.set()


app = FastAPI(title="Zaban Rework API", lifespan=lifespan)
app.include_router(router)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")
