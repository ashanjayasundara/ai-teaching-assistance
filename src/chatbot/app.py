"""FastAPI application factory."""

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI

from chatbot.api.auth_routes import router as auth_router
from chatbot.api.error_handlers import register_error_handlers
from chatbot.api.knowledge_routes import router as knowledge_router
from chatbot.api.routes import router as chat_router
from chatbot.api.session_routes import router as session_router
from chatbot.api.usage_routes import router as usage_router
from chatbot.core.config import Settings, get_settings
from chatbot.core.container import Container
from chatbot.core.logging import configure_logging

logger = logging.getLogger(__name__)

ContainerFactory = Callable[[Settings], Awaitable[Container]]


def create_app(
    settings: Settings | None = None,
    container_factory: ContainerFactory = Container.build,
) -> FastAPI:
    """Build the application. ``container_factory`` can be swapped out in tests."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.container = await container_factory(settings)
        logger.info("Application started (env=%s)", settings.app_env)
        try:
            yield
        finally:
            await app.state.container.close()

    app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)
    register_error_handlers(app)

    for router in (
        auth_router,
        chat_router,
        session_router,
        usage_router,
        knowledge_router,
    ):
        app.include_router(router, prefix="/api/v1")

    @app.get("/health", tags=["Health"])
    def health() -> dict[str, str]:
        return {"status": "healthy", "provider": settings.llm_provider}

    return app
