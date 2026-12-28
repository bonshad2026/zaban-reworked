from contextlib import asynccontextmanager
import threading

from fastapi import FastAPI

from .db import engine, initialize
from .speech import recover_interrupted, run


@asynccontextmanager
async def lifespan(app):
    if engine.dialect.name != "postgresql":
        raise RuntimeError("A shared PostgreSQL DATABASE_URL is required for the speech worker")
    initialize()
    recover_interrupted()
    stop = threading.Event()
    threading.Thread(target=run, args=(stop,), name="speech", daemon=True).start()
    try:
        yield
    finally:
        stop.set()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"status": "ok"}
