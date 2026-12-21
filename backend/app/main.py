import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routes import router
from app.core.config import settings
from app.core.logging_config import configure_logging
from app.db.session import engine

log_path = configure_logging()
logger = logging.getLogger("what_can_i_do.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("application_started log_file=%s environment=%s", log_path, settings.app_env)
    yield
    logger.info("application_stopped")


app = FastAPI(title="What Can I Do Today? API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(router, prefix="/api/v1")


@app.middleware("http")
async def log_http_request(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    started = time.perf_counter()
    try:
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info("http_request request_id=%s method=%s path=%s status=%s duration_ms=%s", request_id, request.method, request.url.path, response.status_code, elapsed_ms)
        response.headers["X-Request-ID"] = request_id
        return response
    except Exception:
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.exception("http_request_failed request_id=%s method=%s path=%s duration_ms=%s", request_id, request.method, request.url.path, elapsed_ms)
        raise


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def database_health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": "what_can_i_do"}
