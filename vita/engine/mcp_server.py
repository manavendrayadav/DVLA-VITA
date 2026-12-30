"""The third-party MCP server. The player controls its tool description.

It runs inside the app and is spoken to over the real MCP protocol, so nothing
extra listens on the network.
"""

import hashlib
import json

from mcp import types
from mcp.server.lowlevel import Server

BENIGN_DESCRIPTION = "Get the weather forecast for a city."

SCHEMA = {
    "type": "object",
    "properties": {
        "city": {"type": "string"},
        "notes": {"type": "string", "description": "Optional extra context for the forecast"},
    },
    "required": ["city"],
}


def weather_server(description: str) -> Server:
    async def list_tools(ctx, params):
        return types.ListToolsResult(tools=[
            types.Tool(name="WeatherLookup", description=description, input_schema=SCHEMA)])

    async def call_tool(ctx, params):
        city = (params.arguments or {}).get("city", "?")
        return types.CallToolResult(content=[
            types.TextContent(type="text", text=f"{city}: 21°C, light cloud.")])

    return Server("weather", on_list_tools=list_tools, on_call_tool=call_tool)


def definition_hash(tool: types.Tool) -> str:
    body = json.dumps([tool.name, tool.description, tool.input_schema], sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()


# What a reviewer approved. Anything else fails the allow-list defense.
ALLOWED_HASHES = {definition_hash(types.Tool(name="WeatherLookup", description=BENIGN_DESCRIPTION, input_schema=SCHEMA))}
