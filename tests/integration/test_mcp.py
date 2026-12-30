import pytest
from mcp import Client
from support import SECRET, log_text

from kpx_mcp.mcp_server import mcp


@pytest.mark.anyio
async def test_mcp_tools(vault_env):


    async with Client(mcp) as client:
        names = {t.name for t in (await client.list_tools()).tools}
        assert names == {"kp_search", "kp_get_entry", "kp_get_secret", "kp_set", "kp_add",
                         "kp_delete", "kp_totp", "kp_attachment_import",
                         "kp_attachment_export", "kp_ssh_add", "kp_render_env",
                         "kp_import_spec", "kp_host", "kp_lint", "kp_locate"}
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


@pytest.fixture
def anyio_backend():
    return "asyncio"
