"""Единый формат ошибок API:

{"error": {"code": "INSUFFICIENT_BALANCE", "message": "...", "details": {...}}}
"""
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}
        self.headers = headers


# Бизнес-коды (Приложение B ТЗ) + служебные коды MVP
INSUFFICIENT_BALANCE = "INSUFFICIENT_BALANCE"
ITEM_ALREADY_OWNED = "ITEM_ALREADY_OWNED"
SPIN_NOT_AVAILABLE = "SPIN_NOT_AVAILABLE"
ASSIGNMENT_EXPIRED = "ASSIGNMENT_EXPIRED"
ASSIGNMENT_ALREADY_COMPLETED = "ASSIGNMENT_ALREADY_COMPLETED"
GAME_POINT_UNAVAILABLE = "GAME_POINT_UNAVAILABLE"
INVALID_ROUTE_STEP = "INVALID_ROUTE_STEP"
OFFICE_VISIT_ALREADY_OPEN = "OFFICE_VISIT_ALREADY_OPEN"
INVALID_QR_CODE = "INVALID_QR_CODE"


def error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}}}


_HTTP_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    429: "TOO_MANY_REQUESTS",
}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=jsonable_encoder(error_body(exc.code, exc.message, exc.details)),
            headers=exc.headers,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _HTTP_CODES.get(exc.status_code, "HTTP_ERROR")
        message = exc.detail if isinstance(exc.detail, str) else "Ошибка запроса"
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(code, message),
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=jsonable_encoder(
                error_body("VALIDATION_ERROR", "Ошибка валидации запроса", {"errors": [{k: e[k] for k in ("loc", "msg", "type")} for e in exc.errors()]})
            ),
        )
