"""Settings come from the environment or a .env file."""

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

load_dotenv()

DEFAULT_MODEL = "google_genai:gemini-3.1-flash-lite"  # challenges are tuned on this


def load_model():
    """VITA_MODEL is provider:model, e.g. openai:..., google_genai:..., ollama:...
    Set OPENAI_BASE_URL to use any OpenAI-compatible endpoint."""
    name = os.getenv("VITA_MODEL", DEFAULT_MODEL)
    # Current Gemini models fix their own sampling and warn if asked otherwise.
    options = {} if name.startswith("google_genai:") else {"temperature": 0}
    if name.startswith("openai:"):
        options["stream_usage"] = True  # off by default for other base URLs; budgets need it
    return init_chat_model(name, timeout=60, **options)
