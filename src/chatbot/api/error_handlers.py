"""Translate domain exceptions into HTTP responses."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from chatbot.core.exceptions import (
    AuthenticationError,
    ChatbotError,
    ConflictError,
    DocumentNotFoundError,
    FeatureUnavailableError,
    InvalidDocumentPathError,
    PermissionDeniedError,
    QuotaExceededError,
    ResourceNotFoundError,
    UnsafeSQLError,
    UnsupportedFileTypeError,
)

logger = logging.getLogger(__name__)

_STATUS_BY_ERROR: dict[type[ChatbotError], int] = {
    InvalidDocumentPathError: 400,
    UnsupportedFileTypeError: 400,
    AuthenticationError: 401,
    PermissionDeniedError: 403,
    DocumentNotFoundError: 404,
    ResourceNotFoundError: 404,
    ConflictError: 409,
    UnsafeSQLError: 422,
    QuotaExceededError: 429,
    FeatureUnavailableError: 503,
}


def _status_for(error: ChatbotError) -> int:
    for error_type, status in _STATUS_BY_ERROR.items():
        if isinstance(error, error_type):
            return status
    return 500


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ChatbotError)
    async def handle_chatbot_error(_: Request, exc: ChatbotError) -> JSONResponse:
        status = _status_for(exc)
        if status >= 500:
            logger.error("Application error: %s", exc, exc_info=exc)
        headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
        return JSONResponse(status_code=status, content={"detail": str(exc)}, headers=headers)
