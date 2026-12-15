from fastapi import FastAPI
from chatbot.core.config import settings
from chatbot.api.routes import router
from chatbot.api.knowledge_routes import router as knowledge_router
from chatbot.core.dependencies import get_database_service

app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
)

app.include_router(router, prefix="/api/v1")
app.include_router(
    knowledge_router,
    prefix="/api/v1",
)


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "provider": settings.LLM_PROVIDER,
    }
