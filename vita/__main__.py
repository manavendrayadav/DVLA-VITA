"""python -m vita — start the workshop server."""

import json
import logging
import os
import sys

import uvicorn

from .api.app import app_from_env
from .config import missing_key


class JsonLines(logging.Formatter):
    def format(self, record):
        return json.dumps({"time": self.formatTime(record), "level": record.levelname,
                           "logger": record.name, "message": record.getMessage()})


handler = logging.StreamHandler()
handler.setFormatter(JsonLines())
log = logging.getLogger("vita")
log.addHandler(handler)
log.setLevel(logging.INFO)

if problem := missing_key():
    sys.exit(problem)

# A browser left open must not stop the server from closing.
uvicorn.run(app_from_env(), host=os.getenv("VITA_HOST") or "127.0.0.1", port=int(os.getenv("VITA_PORT") or 8000),
            timeout_graceful_shutdown=5)
