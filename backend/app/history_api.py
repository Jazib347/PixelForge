"""Standalone entry point for the history handoff."""
from fastapi import FastAPI

from .routes.history import router

app = FastAPI()
app.include_router(router)
