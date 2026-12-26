"""Local-only dashboard. Start with python app.py."""

import os
import re
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from cloudscope import aws, demo
from cloudscope.checks import CHECKS
from cloudscope.store import History

ROOT = Path(__file__).resolve().parent


def create_app(data=None):
    mode = os.getenv("CLOUDSCOPE_MODE", "demo")
    if mode not in ("demo", "aws"):
        raise ValueError("CLOUDSCOPE_MODE must be demo or aws")
    sandbox = mode == "demo"
    regions = demo.REGIONS
    account = "demo"
    if not sandbox:
        account = os.getenv("CLOUDSCOPE_ACCOUNT_ID", "")
        regions = tuple(
            dict.fromkeys(
                r.strip()
                for r in os.getenv("CLOUDSCOPE_REGIONS", "ap-south-1").split(",")
            )
        )
        if not re.fullmatch(r"[0-9]{12}", account):
            raise ValueError(
                "Set CLOUDSCOPE_ACCOUNT_ID to the expected 12-digit AWS account"
            )
        if not 1 <= len(regions) <= 8 or not all(
            re.fullmatch(r"[a-z]{2}-[a-z-]{2,20}-[0-9]", r) for r in regions
        ):
            raise ValueError("Specify 1 to 8 comma-separated AWS regions")
    filename = "_".join([account, *sorted(regions)]) + ".sqlite3"
    history = History((data or ROOT / "data") / filename, regions)
    lock = Lock()

    @asynccontextmanager
    async def lifespan(app):
        history.initialize(datetime.now(UTC), sandbox)
        yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        )
        return response

    @app.get("/healthz")
    def health():
        return {"status": "ok", "mode": mode}

    @app.get("/api/scans")
    def dashboard(snapshot: int | None = None):
        try:
            result = history.read(snapshot)
        except KeyError:
            raise HTTPException(404, "Scan is no longer available.") from None
        return {
            **result,
            "mode": mode,
            "account": account,
            "regions": regions,
            "checks": CHECKS,
            "scenarios": demo.SCENARIOS if sandbox else {},
        }

    @app.post("/api/scans")
    def run(request: Request, scenario: str | None = None):
        # No CORS. Require a custom header to prevent cross-site form submissions.
        if request.headers.get("x-cloudscope") != "scan":
            raise HTTPException(403, "Missing scan header.")
        if scenario is not None and (not sandbox or scenario not in demo.SCENARIOS):
            raise HTTPException(400, "Unknown or unavailable demo scenario.")
        if not lock.acquire(blocking=False):
            raise HTTPException(409, "A scan is already running. Try again shortly.")
        try:
            now = datetime.now(UTC)
            if sandbox:
                scenario = scenario or "baseline"
                rows = demo.scan(scenario=scenario)
            else:
                rows = aws.scan(regions, account, now)
            history.save(now, rows, scenario)
            return dashboard()
        except aws.AccountMismatch:
            raise HTTPException(
                403, "AWS account mismatch. Check your profile and expected account ID."
            ) from None
        except (BotoCoreError, ClientError) as exc:
            code = type(exc).__name__
            if isinstance(exc, ClientError):
                code = exc.response["Error"]["Code"]
            raise HTTPException(
                502,
                f"AWS scan failed ({code}). Check credentials, regions and permissions. No snapshot saved.",
            ) from None
        finally:
            lock.release()

    app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="static")
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.getenv("CLOUDSCOPE_HOST", "127.0.0.1"),
        port=8000,
        proxy_headers=False,
    )
