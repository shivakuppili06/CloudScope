"""Single-process local console or disposable test worker."""

import asyncio
import gzip
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError
from urllib.request import Request as InternalRequest

import uvicorn
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import metrics, monitor

logger = logging.getLogger(__name__)
STARTED = time.time()
MARKER = Path("/tmp/cloudscope-recovering")
DELAY = 12
LOAD_SECONDS = 30
MAX_BATCH_AGE = 10
CONTROL = "X-CloudScope-Lab"


def process_batch(save):
    """Compress a batch of sample events. Only one disposable output file is kept."""
    lines = (f"event={i} duration_ms={i % 71} status=200\n" for i in range(15000))
    content = gzip.compress("".join(lines).encode(), compresslevel=6)
    if not save:
        return
    with Path("/tmp/cloudscope-batch.gz").open("wb") as out:
        out.write(content)
        out.flush()
        os.fsync(out.fileno())


async def workload(app):
    next_write = 0
    while True:
        save = time.monotonic() >= next_write
        try:
            await asyncio.to_thread(process_batch, save)
        except OSError:
            app.state.last_batch = None
            logger.exception("Could not save batch. Retrying in 10 seconds.")
            await asyncio.sleep(10)
            continue
        app.state.last_batch = time.monotonic()
        if save:
            next_write = time.monotonic() + 30
        if time.monotonic() >= app.state.busy_until:
            await asyncio.sleep(2)


def check_control(request):
    if request.headers.get(CONTROL) != "local":
        raise HTTPException(403, "Local dashboard control header required.")


async def exit_worker():
    # Only called in the designated worker, after its response has been sent.
    await asyncio.sleep(0.3)
    os._exit(42)


def create_app(role, web=Path("web")):
    if role not in {"worker", "console"}:
        raise ValueError("Set ROLE to console or worker")
    worker = role == "worker"

    @asynccontextmanager
    async def lifespan(app):
        app.state.busy_until = 0
        app.state.last_batch = None
        if worker and MARKER.exists():
            MARKER.unlink()
            await asyncio.sleep(DELAY)
        task = asyncio.create_task(workload(app)) if worker else None
        app.state.batch_task = task
        try:
            yield
        finally:
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["localhost", "127.0.0.1", role, "testserver"],
    )

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; "
            "form-action 'none'; base-uri 'none'; object-src 'none'"
        )
        return response

    async def require_progress():
        if not worker:
            return
        last = app.state.last_batch
        if (
            app.state.batch_task.done()
            or last is None
            or time.monotonic() - last > MAX_BATCH_AGE
        ):
            raise HTTPException(503, "Worker is not completing batches.")

    @app.get("/healthz", dependencies=[Depends(require_progress)])
    def health():
        return {"status": "ok", "role": role}

    @app.get("/metrics", dependencies=[Depends(require_progress)])
    def scrape():
        values = metrics.collect(STARTED)
        return PlainTextResponse(
            metrics.exposition(values), media_type="text/plain; version=0.0.4"
        )

    if worker:

        @app.post("/exercise/{action}")
        async def exercise(
            action: Literal["load", "restart"], request: Request, tasks: BackgroundTasks
        ):
            check_control(request)
            if time.time() - STARTED < 10 or time.monotonic() < app.state.busy_until:
                raise HTTPException(
                    409, "The worker is starting or another drill is running."
                )
            if action == "load":
                app.state.busy_until = time.monotonic() + LOAD_SECONDS
                return {"action": action, "seconds": LOAD_SECONDS}
            MARKER.touch()
            app.state.busy_until = float("inf")
            tasks.add_task(exit_worker)
            return {"action": action, "seconds": DELAY}

        return app

    @app.get("/api/live")
    def live(window: int = 300, chart: Literal["cpu", "memory", "io"] = "cpu"):
        if window not in monitor.WINDOWS:
            raise HTTPException(400, "Unsupported time range.")
        try:
            return monitor.snapshot(window, chart)
        except (OSError, ValueError, KeyError):
            raise HTTPException(
                503, "Prometheus is unavailable. Check the monitoring stack."
            ) from None

    @app.post("/api/drill/{action}")
    def drill(action: Literal["restart", "load"], request: Request):
        check_control(request)
        if request.headers.get("sec-fetch-site") not in (None, "same-origin"):
            raise HTTPException(403, "Use the local dashboard.")
        target = InternalRequest(
            "http://worker:8080/exercise/" + action,
            method="POST",
            headers={CONTROL: "local"},
        )
        try:
            with monitor.LOCAL.open(target, timeout=3) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code == 409:
                raise HTTPException(
                    409, "The worker is busy or warming up. Try again shortly."
                ) from None
            raise HTTPException(502, "Worker rejected the drill.") from None
        except OSError:
            raise HTTPException(
                503, "Worker is unreachable. Wait for recovery."
            ) from None

    app.mount("/", StaticFiles(directory=web, html=True), name="static")
    return app


if __name__ == "__main__":
    uvicorn.run(
        create_app(os.environ["ROLE"]),
        host="0.0.0.0",
        port=8080,
        access_log=False,
        proxy_headers=False,
    )
