"""ASGI entrypoint: ``uvicorn chatbot.main:app``."""

from chatbot.app import create_app

app = create_app()
