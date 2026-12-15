"""Translate domain exceptions into HTTP responses."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from chatbot.core.exceptions import (
    ChatbotError,
    DocumentNotFoundError,
    FeatureUnavailableError,
    InvalidDocumentPathError,
    UnsafeSQLError,
    UnsupportedFileTypeError,
)

logger = logging.getLogger(__name__)

_STATUS_BY_ERROR: dict[type[ChatbotError], int] = {
    InvalidDocumentPathError: 400,
    UnsupportedFileTypeError: 400,
    DocumentNotFoundError: 404,
    UnsafeSQLError: 422,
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
        return JSONResponse(status_code=status, content={"detail": str(exc)})
