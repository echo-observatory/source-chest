"""The MCP server, through an in-memory client (README, "MCP server")."""

from __future__ import annotations

import asyncio
import json

from mcp import types
from mcp.shared.memory import create_connected_server_and_client_session

from conftest import all_public, copy_bundle
from source_chest.answers import Chest
from source_chest.bundle import open_bundle
from source_chest.chest import build
from source_chest.server import cloud_app, make_server


def call(chest: Chest, tool: str, args: dict, client: str = "LM Studio"):
    async def go():
        server = make_server(chest)
        async with create_connected_server_and_client_session(
                server, client_info=types.Implementation(name=client, version="1")) as session:
            init = session  # noqa: F841
            tools = await session.list_tools()
            result = await session.call_tool(tool, args)
            return tools, result
    return asyncio.run(go())


def answer(result) -> dict:
    assert not result.isError, result.content
    return json.loads(result.content[0].text)


def test_tools(chest):
    tools, _ = call(chest, "chest_description", {})
    assert {t.name for t in tools.tools} == {"chest_description", "get_claim_sources", "get_statement_source",
                                             "get_document"}


def test_instructions_say_restricted(chest):
    server = make_server(chest)
    assert "RESTRICTED" in server.instructions and "local model" in server.instructions


def test_claim_sources_over_mcp(chest):
    _, result = call(chest, "get_claim_sources", {"claim_id": "c-1", "full_text": False})
    data = answer(result)
    assert [s["statement"]["id"] for s in data["statements"]] == ["d-1-s1", "d-2-s1"]
    assert "notice" in data and "client_warning" not in data


def test_a_cloud_app_on_a_restricted_chest_is_warned(chest, capfd):
    _, result = call(chest, "get_statement_source", {"statement_id": "d-1-s1"}, client="claude-ai")
    assert "looks like a cloud app" in answer(result)["client_warning"]
    assert "WARNING: claude-ai looks like a cloud app" in capfd.readouterr().err


def test_a_cloud_app_on_a_public_chest_is_not(tmp_path):
    data, _ = build(open_bundle(copy_bundle(tmp_path, edit=all_public)))
    _, result = call(Chest(data, "https://x.example/c.chest.html"), "get_document", {"document_id": "d-1"},
                     client="claude-ai")
    out = answer(result)
    assert "client_warning" not in out and "notice" not in out


def test_an_unknown_id_is_an_error(chest):
    _, result = call(chest, "get_claim_sources", {"claim_id": "c-9"})
    assert result.isError and "no claim has the id" in result.content[0].text


def test_cloud_app_names():
    assert cloud_app("claude-ai") and cloud_app("ChatGPT") and cloud_app("Cursor")
    assert not cloud_app("LM Studio") and not cloud_app("jan") and not cloud_app(None)
