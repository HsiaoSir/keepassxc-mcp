import json

import pytest

from kpx_mcp import cli
from kpx_mcp.editing.entries import add_entry
from kpx_mcp.lookup.hosts import host
from kpx_mcp.lookup.lint import lint


@pytest.mark.parametrize(("url", "name"), [
    ("github.com", "github.com"), ("GitHub.com/login?x=1", "github.com"), ("example.org:8443", "example.org"),
    ("root@10.0.0.7:22", "10.0.0.7"), ("192.0.2.5", "192.0.2.5"), ("fe80::1", "fe80::1"), ("[fe80::2]:22", "[fe80::2]"),
    ("https://user:pw@shop.example/x", "shop.example")])
def test_urls_without_a_scheme_are_found(vault_env, url, name):
    add_entry("Web/Login", password="p" * 10, url=url)
    found = host(name)
    assert found["match"] == "exact" and found["hosts"][0]["addresses"] == [name]


@pytest.mark.parametrize("url", ["see the notes", "{REF:A@I:00000000000000000000000000000000}", "/local/path"])
def test_text_that_is_no_address_is_ignored(vault_env, url):
    add_entry("Web/Login", password="p" * 10, url=url)
    assert host("web")["hosts"][0]["addresses"] == []


@pytest.mark.parametrize("group", ["Shared", "People", "SSH Keys", "PKI", "External", "Archive"])
def test_no_group_name_is_special_by_default(vault_env, group):
    add_entry(f"{group}/Login", password="p" * 10, url="https://box.example")
    assert host("box.example")["count"] == 1


def test_skipped_groups_are_configurable_and_mentioned(vault_env, monkeypatch):
    add_entry("Old/Box/a", password="p" * 10, url="https://box.example")
    add_entry("Older/Box/b", password="p" * 10, url="https://new.example")
    monkeypatch.setenv("KPX_HOST_SKIP_GROUPS", "Old, Gone")
    found = host("box.example")
    assert found["count"] == 0 and found["skipped_groups"] == {"Old": 1}
    assert "kp_search" in found["hint"] and "KPX_HOST_SKIP_GROUPS" in found["hint"]
    assert "skipped_groups" not in host("new.example") and host("new.example")["count"] == 1
    assert [p for p in lint(hygiene=True)["site_login_without_url"] if p.startswith("Old/")] == []


def test_skipped_groups_come_from_the_settings_file_too(vault_env, monkeypatch, capsys):
    file = vault_env / "home" / ".config" / "kpx" / "config.json"
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps({"host_skip_groups": ["Old"]}), encoding="utf-8")
    add_entry("Old/Box/a", password="p" * 10, url="https://box.example")
    assert host("box.example")["count"] == 0
    assert cli.main(["config"]) == 0
    shown = json.loads(capsys.readouterr().out)["settings"]["host_skip_groups"]
    assert shown == {"value": ["Old"], "source": str(file)}
    monkeypatch.setenv("KPX_HOST_SKIP_GROUPS", "")
    assert host("box.example")["count"] == 1


@pytest.mark.parametrize("value", ["Old", [""], [5], {"Old": 1}])
def test_a_wrong_list_of_skipped_groups_is_an_error(vault_env, capsys, value):
    file = vault_env / "home" / ".config" / "kpx" / "config.json"
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps({"host_skip_groups": value}), encoding="utf-8")
    assert cli.main(["host", "x"]) == 1
    assert "host_skip_groups" in json.loads(capsys.readouterr().err)["error"]


def test_nothing_found_points_to_the_search(vault_env):
    found = host("missing.example")
    assert found["count"] == 0 and "kp_search" in found["hint"] and "skipped_groups" not in found


def test_a_skipped_group_outside_the_allowed_ones_is_not_mentioned(vault_env, monkeypatch):
    from kpx_mcp.entries.scope import limited_to

    add_entry("Private/Box/a", password="p" * 10, url="https://box.example")
    monkeypatch.setenv("KPX_HOST_SKIP_GROUPS", "Private")
    with limited_to(("Work",)):
        assert "Private" not in json.dumps(host("box.example"))
