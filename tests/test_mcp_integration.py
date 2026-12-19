"""End-to-end test: start the server over stdio and talk to it like a Host would.

This checks the parts the unit tests can't: the protocol handshake,
tools/list (names + inputSchema) and tools/call through FastMCP.
"""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_TOOLS = {
    "convert_to_hebrew",
    "convert_to_gregorian",
    "get_upcoming_holidays",
    "get_parasha",
    "days_until",
}


async def _session_run(fn):
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "main.py")], cwd=str(ROOT))
    async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
        await client.initialize()
        return await fn(client)


def _call(name, args):
    async def go(client):
        res = await client.call_tool(name, args)
        return json.loads(res.content[0].text)

    return asyncio.run(_session_run(go))


def test_tools_list():
    async def go(client):
        return (await client.list_tools()).tools

    tools = asyncio.run(_session_run(go))
    assert {t.name for t in tools} == EXPECTED_TOOLS
    for t in tools:
        assert "Use when" in t.description, f"{t.name} description is missing 'Use when'"
        for prop, schema in t.inputSchema["properties"].items():
            assert schema.get("description"), f"{t.name}.{prop} has no description"


def test_call_success_over_protocol():
    out = _call("days_until", {"target": "פורים", "from_date": "2026-12-14"})
    assert out["ok"] is True and out["data"]["days"] == 99


def test_out_of_range_day_returns_structured_error():
    out = _call("convert_to_gregorian", {"hebrew_year": 5787, "hebrew_month": "תשרי", "hebrew_day": 31})
    assert out["ok"] is False
    assert out["error"]["code"] == "VALIDATION_ERROR"


def test_call_validation_error_is_structured():
    out = _call("get_upcoming_holidays", {"days_ahead": 999})
    assert out["ok"] is False
    assert out["error"]["code"] == "VALIDATION_ERROR"
    assert out["error"]["hint"]
