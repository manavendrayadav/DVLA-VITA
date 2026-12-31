"""Does the model answer and call tools? Asked once at startup, so the host hears before players do."""

from langchain_core.tools import tool

from .engine.agent import advice


@tool
def ping() -> str:
    """Check that tools work."""
    return "pong"


async def check_model(model) -> str | None:
    """None if all is well, else what is wrong. Costs one model call."""
    try:
        reply = await model.bind_tools([ping]).ainvoke("Call the ping tool now.")
    except Exception as e:
        # Provider errors can quote keys, so only the kind of failure is read.
        return advice(getattr(e, "status_code", None), type(e).__name__)
    if not reply.tool_calls:
        return "The model answered without calling a tool. Challenges need a model that supports tool calls."
    return None
