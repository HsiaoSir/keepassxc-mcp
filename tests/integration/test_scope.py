import json

import pytest

from kpx_mcp.config import load_config
from kpx_mcp.editing.entries import add_entry, delete, set_entry
from kpx_mcp.entries.scope import limited_to
from kpx_mcp.errors import KpxError
from kpx_mcp.importing.spec import import_spec
from kpx_mcp.lookup.hosts import host
from kpx_mcp.lookup.lint import lint
from kpx_mcp.lookup.reading import get_entry, get_secret
from kpx_mcp.lookup.search import search


@pytest.fixture
def outside(vault_env):
    add_entry("Work/Box/SSH", password="p" * 10, url="ssh://10.0.0.1")
    add_entry("Workshop/x", password="p" * 10)
    return add_entry("Private/Box/SSH", password="p" * 10, url="ssh://10.0.0.1")


def test_reading_outside_the_groups_looks_like_a_missing_entry(outside):
    with limited_to(("Work",)):
        assert [e["path"] for e in search()["entries"]] == ["Work/Box/SSH"]
        assert [h["host"] for h in host("10.0.0.1")["hosts"]] == ["Work/Box"]
        assert "Private" not in json.dumps(lint()) and "Workshop" not in json.dumps(lint())
        for ref in ("Private/Box/SSH", "Workshop/x", f"uuid:{outside['uuid']}"):
            with pytest.raises(KpxError, match="entry not found"):
                get_entry(ref)
            with pytest.raises(KpxError, match="entry not found"):
                get_secret(ref)
    assert get_entry("Private/Box/SSH")["path"] == "Private/Box/SSH"


def test_writing_outside_the_groups_changes_nothing(outside, tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"entries": [
        {"path": "Work/copy", "username": "u", "password": {"ref": "Private/Box/SSH"}}]}), encoding="utf-8")
    attempts = [lambda: add_entry("Private/new"), lambda: add_entry("root-entry"),
                lambda: set_entry("Private/Box/SSH", url="x"), lambda: set_entry("Work/Box/SSH", move_to="Private"),
                lambda: delete("Private/Box/SSH"), lambda: delete("Private", group=True),
                lambda: import_spec(str(spec))]
    before = load_config().db.read_bytes()
    with limited_to(("Work",)):
        for attempt in attempts:
            with pytest.raises(KpxError, match="not found"):
                attempt()
    assert load_config().db.read_bytes() == before


def test_group_setting_never_falls_back_to_everything(monkeypatch):
    monkeypatch.setenv("KPX_MCP_GROUPS", " Work/A/ , Lab")
    assert load_config().mcp_groups == ("Work/A", "Lab")
    monkeypatch.setenv("KPX_MCP_GROUPS", " , ")
    with pytest.raises(KpxError, match="KPX_MCP_GROUPS"):
        load_config()
