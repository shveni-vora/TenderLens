"""Structured request logging and a stable error response format."""

import json
import logging
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymongo.errors import ConnectionFailure
from starlette.exceptions import HTTPException

logger = logging.getLogger("tenderlens")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        event = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        event.update(getattr(record, "event_fields", {}))
        return json.dumps(event)


def configure_logging(level: str) -> None:
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False


def error(request: Request, status: int, code: str, detail: str, headers=None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"code": code, "detail": detail, "request_id": request.state.request_id},
        headers=headers,
    )


def add_request_handling(app: FastAPI) -> None:
    @app.middleware("http")
    async def observe_request(request: Request, call_next):
        request.state.request_id = uuid4().hex
        started = perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.error("unhandled_request_error", extra={"event_fields": {
                "request_id": request.state.request_id, "error_type": type(exc).__name__,
            }})
            response = error(request, 500, "internal_error", "An unexpected error occurred.")

        response.headers["X-Request-ID"] = request.state.request_id
        route = request.scope.get("route")
        logger.info("request_completed", extra={"event_fields": {
            "request_id": request.state.request_id,
            "method": request.method,
            "route": getattr(route, "path", None),
            "status": response.status_code,
            "duration_ms": round((perf_counter() - started) * 1000, 2),
        }})
        return response

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException):
        return error(request, exc.status_code, "http_error", str(exc.detail), exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, _exc: RequestValidationError):
        return error(request, 422, "validation_error", "Request validation failed.")

    @app.exception_handler(ConnectionFailure)
    async def handle_database_error(request: Request, _exc: ConnectionFailure):
        return error(request, 503, "database_unavailable", "Database is temporarily unavailable.")
