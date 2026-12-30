import pytest
from mcp import Client
from support import SECRET, log_text

from kpx_mcp.config import load_config
from kpx_mcp.editing.entries import add_entry
from kpx_mcp.mcp_server import create_server

READ = {"kp_search", "kp_groups", "kp_get_entry", "kp_host", "kp_lint"}
WRITE = {"kp_add", "kp_set", "kp_delete"}
REVEAL = {"kp_get_secret", "kp_totp", "kp_ssh_add"}
WRITE_FILES = {"kp_attachment_import", "kp_import_spec"}
REVEAL_FILES = {"kp_attachment_export", "kp_render_env", "kp_locate"}


@pytest.mark.anyio
async def test_mcp_tools(vault_env, monkeypatch, tmp_path):
    monkeypatch.setenv("KPX_MCP_FILES", "1")
    monkeypatch.setenv("KPX_MCP_FILE_DIRS", str(tmp_path))
    monkeypatch.setenv("KPX_MCP_WRITE", "1")
    monkeypatch.setenv("KPX_MCP_REVEAL", "1")
    async with Client(create_server(load_config())) as client:
        names = {t.name for t in (await client.list_tools()).tools}
        assert names == READ | WRITE | REVEAL | WRITE_FILES | REVEAL_FILES
        r = await client.call_tool("kp_add", {"path": "M/e", "username": "u",
                                              "password": SECRET, "tags": ["mcp"]})
        assert not r.is_error and r.structured_content["path"] == "M/e"
        r = await client.call_tool("kp_search", {"query": "e", "tag": "mcp"})
        assert r.structured_content["count"] == 1
        r = await client.call_tool("kp_get_secret", {"ref": "M/e"})
        assert r.structured_content["value"] == SECRET
        r = await client.call_tool("kp_set", {"refs": ["M/e"], "url": "https://x"})
        assert r.structured_content["updated"][0]["changed"] == ["url"]
        r = await client.call_tool("kp_get_entry", {"ref": "M/nope"})
        assert r.is_error and "entry not found" in r.content[0].text
        r = await client.call_tool("kp_delete", {"refs": ["M/e"]})
        assert r.structured_content["backup"]
    assert '"via": "mcp"' in log_text(vault_env)


@pytest.mark.anyio
@pytest.mark.parametrize(("setting", "extra"), [(None, set()), ("KPX_MCP_WRITE", WRITE), ("KPX_MCP_REVEAL", REVEAL)])
async def test_only_granted_tools_are_offered(vault_env, monkeypatch, setting, extra):
    if setting:
        monkeypatch.setenv(setting, "1")
    async with Client(create_server(load_config())) as client:
        assert {t.name for t in (await client.list_tools()).tools} == READ | extra


@pytest.mark.anyio
async def test_values_stay_hidden_by_default(vault_env):
    add_entry("M/e", password=SECRET, attributes={"KEY": SECRET}, protected=["KEY"])
    async with Client(create_server(load_config())) as client:
        shown = await client.call_tool("kp_get_entry", {"ref": "M/e"})
        assert not shown.is_error and SECRET not in shown.content[0].text
        refused = await client.call_tool("kp_get_entry", {"ref": "M/e", "reveal": True})
        assert refused.is_error and "KPX_MCP_REVEAL" in refused.content[0].text
        assert SECRET not in refused.content[0].text
        assert (await client.call_tool("kp_get_secret", {"ref": "M/e"})).is_error


@pytest.mark.anyio
async def test_group_limit_applies_to_every_call(vault_env, monkeypatch):
    add_entry("Work/a", password="p" * 10)
    add_entry("Private/b", password="p" * 10)
    monkeypatch.setenv("KPX_MCP_GROUPS", "Work")
    async with Client(create_server(load_config())) as client:
        found = (await client.call_tool("kp_search", {})).structured_content["entries"]
        assert [e["path"] for e in found] == ["Work/a"]
        assert (await client.call_tool("kp_get_entry", {"ref": "Private/b"})).is_error


@pytest.fixture
def anyio_backend():
    return "asyncio"
