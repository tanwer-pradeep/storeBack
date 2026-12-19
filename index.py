"""Vercel entrypoint: Vercel looks for an ASGI `app` in index.py at the project root."""
from app.main import app  # noqa: F401
