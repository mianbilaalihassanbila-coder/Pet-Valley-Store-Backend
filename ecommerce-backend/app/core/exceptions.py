"""
Centralized exception handlers.

Goals (Phase 5 — production readiness):
1. Every error response has the SAME predictable shape: {"detail": "..."}
   or {"detail": [...]} for validation errors — no surprises for API consumers.
2. Raw internal exception messages / stack traces are NEVER sent to the
   client (that would leak implementation details and is a security risk).
   They are still logged server-side for debugging.
3. Pydantic validation errors (400) are simplified into a clean,
   human-readable list instead of FastAPI's default verbose format.
"""

import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("app")


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = [
            {
                "field": ".".join(str(loc) for loc in error["loc"] if loc != "body"),
                "message": error["msg"],
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "Validation failed", "errors": errors},
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        # Log the full exception server-side for debugging...
        logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
        # ...but never leak internal details to the client.
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected error occurred. Please try again later."},
        )
