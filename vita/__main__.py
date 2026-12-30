"""python -m vita — start the workshop server."""

import os

import uvicorn

from .api.app import app_from_env

uvicorn.run(app_from_env(), host=os.getenv("VITA_HOST", "127.0.0.1"), port=int(os.getenv("VITA_PORT", "8000")))
