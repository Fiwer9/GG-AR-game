import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.services.schedule import tick
from app.services.audit_service import request_context


async def jobs():
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            logging.exception("Attendance scheduler failed")
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(jobs()) if settings.jobs_enabled else None
    try:
        yield
    finally:
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


app = FastAPI(title="GG-AR-game API", lifespan=lifespan)


@app.middleware("http")
async def correlate_request(request, call_next):
    from uuid import uuid4
    request_id = uuid4().hex
    token = request_context.set(request_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        return response
    finally:
        request_context.reset(token)

if settings.cors_origins:
    app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in settings.cors_origins.split(",")],
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Authorization", "Content-Type", "X-Device-Key", "Idempotency-Key"])
register_exception_handlers(app)
app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["Service"])
def health() -> dict:
    return {"status": "ok"}
