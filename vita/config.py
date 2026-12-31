"""Settings come from the environment or a .env file."""

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

load_dotenv()

DEFAULT_MODEL = "google_genai:gemini-3.1-flash-lite"  # challenges are tuned on this


def model_name() -> str:
    return os.getenv("VITA_MODEL") or DEFAULT_MODEL


def model_per_minute() -> int:
    """Model calls a minute for the whole workshop; 0 means no queue. OpenRouter's free
    models allow 20, so they default to a little under."""
    set_to = os.getenv("VITA_MODEL_PER_MINUTE")
    return int(set_to) if set_to else (18 if model_name().endswith(":free") else 0)


def load_fallback():
    """VITA_FALLBACK_MODEL answers when the first model fails. Optional."""
    name = os.getenv("VITA_FALLBACK_MODEL")
    return load_model(name) if name else None


def load_model(name: str = ""):
    """VITA_MODEL is provider:model, e.g. openai:..., google_genai:..., ollama:...
    Set OPENAI_BASE_URL to use any OpenAI-compatible endpoint."""
    name = name or model_name()
    # Current Gemini models fix their own sampling and warn if asked otherwise.
    options = {} if name.startswith("google_genai:") else {"temperature": 0}
    if name.startswith("openai:"):
        options["stream_usage"] = True  # off by default for other base URLs; budgets need it
    if not name.startswith("ollama:"):
        options["max_retries"] = 3  # the client backs off between tries
    return init_chat_model(name, timeout=60, **options)
