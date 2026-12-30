import json

import pytest
from mcp import Client

from kpx_mcp.config import load_config
from kpx_mcp.editing.entries import add_entry, delete
from kpx_mcp.mcp_server import create_server

SIZE_LIMIT = 16_000


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def everything_allowed(vault_env, monkeypatch, tmp_path):
    for name in ("KPX_MCP_WRITE", "KPX_MCP_REVEAL", "KPX_MCP_FILES"):
        monkeypatch.setenv(name, "1")
    monkeypatch.setenv("KPX_MCP_FILE_DIRS", str(tmp_path))


async def listed_tools():
    async with Client(create_server(load_config())) as client:
        return (await client.list_tools()).tools


async def call(name, **arguments):
    async with Client(create_server(load_config())) as client:
        answer = await client.call_tool(name, arguments)
        return answer.content[0].text if answer.is_error else answer.structured_content


@pytest.mark.anyio
async def test_every_parameter_is_described(everything_allowed):
    tools = await listed_tools()
    missing = [f"{tool.name}.{name}" for tool in tools for name, schema in tool.input_schema["properties"].items()
               if len(schema.get("description", "")) < 8]
    assert tools and missing == []


@pytest.mark.anyio
async def test_descriptions_stay_short(everything_allowed):
    tools = await listed_tools()
    listed = json.dumps([tool.model_dump(by_alias=True, exclude_none=True, mode="json") for tool in tools],
                        separators=(",", ":"))
    assert len(listed.encode()) < SIZE_LIMIT
    assert not [tool.name for tool in tools if "\n" in tool.description or "  " in tool.description]


@pytest.mark.anyio
async def test_groups_are_listed_without_the_recycle_bin(vault_env):
    add_entry("Work/Web/a", password="p" * 10)
    add_entry("Work/Web/b", password="p" * 10)
    add_entry("Home/c", password="p" * 10)
    add_entry("Home/d", password="p" * 10)
    delete("Home/d")
    answer = await call("kp_groups")
    assert answer == {"count": 3, "total": 3, "groups": [
        {"path": "Home", "entries": 1}, {"path": "Work", "entries": 0}, {"path": "Work/Web", "entries": 2}]}
    assert (await call("kp_groups", parent="Work"))["groups"] == [{"path": "Work/Web", "entries": 2}]
    limited = await call("kp_groups", limit=1)
    assert (limited["count"], limited["total"]) == (1, 3)
    assert "group not found" in await call("kp_groups", parent="Nowhere")


@pytest.mark.anyio
async def test_groups_respect_the_group_limit(vault_env, monkeypatch):
    add_entry("Work/Web/a", password="p" * 10)
    add_entry("Work/Mail/b", password="p" * 10)
    add_entry("Private/c", password="p" * 10)
    monkeypatch.setenv("KPX_MCP_GROUPS", "Work/Web")
    assert (await call("kp_groups"))["groups"] == [{"path": "Work/Web", "entries": 1}]
    assert "group not found" in await call("kp_groups", parent="Private")


@pytest.mark.anyio
async def test_groups_with_the_same_path_can_be_told_apart(vault_env):
    from kpx_mcp.storage.vault import vault

    with vault(write=True) as kp:
        identifiers = {kp.add_group(kp.root_group, "Twin").uuid.hex for _ in range(2)}
    assert {group["ref"] for group in (await call("kp_groups"))["groups"]} == {f"uuid:{i}" for i in identifiers}


@pytest.mark.anyio
@pytest.mark.parametrize("tag", ["mail", "123"])
async def test_a_single_tag_may_be_a_string(everything_allowed, tag):
    await call("kp_add", path="A/b", tags=tag)
    assert (await call("kp_get_entry", ref="A/b"))["tags"] == [tag]
    await call("kp_set", refs=["A/b"], add_tags="second")
    assert (await call("kp_get_entry", ref="A/b"))["tags"] == [tag, "second"]
