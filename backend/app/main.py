"""FastAPI application entrypoint for TenderLens."""

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool

from app.api.routes import admin, auth, businesses, collection, documents, extraction, health, insights, matching, workspace
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.db.mongodb import mongo_manager

logger = logging.getLogger("tenderlens.app")


def verify_database() -> None:
    try:
        mongo_manager.connect().command("ping")
    except PyMongoError as exc:
        logger.warning("MongoDB startup check failed (%s)", type(exc).__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize MongoDB connection on startup and close cleanly on shutdown."""
    try:
        await run_in_threadpool(verify_database)
        yield
    finally:
        mongo_manager.close()
        logger.info("TenderLens API shutdown complete.")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    configure_logging(debug=settings.APP_DEBUG)

    application = FastAPI(
        title=settings.APP_NAME,
        description="AI-powered Indian government tender intelligence platform API.",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    @application.middleware("http")
    async def attach_request_id(request: Request, call_next):
        request.state.request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)

    application.include_router(health.router, prefix=settings.API_V1_PREFIX)
    application.include_router(auth.router, prefix=settings.API_V1_PREFIX)
    application.include_router(businesses.router, prefix=settings.API_V1_PREFIX)
    application.include_router(admin.router, prefix=settings.API_V1_PREFIX)
    application.include_router(collection.router, prefix=settings.API_V1_PREFIX)
    application.include_router(documents.router, prefix=settings.API_V1_PREFIX)
    application.include_router(extraction.router, prefix=settings.API_V1_PREFIX)
    application.include_router(insights.router, prefix=settings.API_V1_PREFIX)
    application.include_router(matching.router, prefix=settings.API_V1_PREFIX)
    application.include_router(workspace.router, prefix=settings.API_V1_PREFIX)

    return application


app = create_app()
