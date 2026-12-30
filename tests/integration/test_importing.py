import json
from pathlib import Path

import pytest
from support import SECRET, log_text

from kpx_mcp.editing.entries import add_entry
from kpx_mcp.entries.references import find_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.importing.spec import import_spec
from kpx_mcp.injection.render import render_env
from kpx_mcp.integrations.ssh_agent.keeagent import keeagent_attachment
from kpx_mcp.lookup.hosts import host
from kpx_mcp.lookup.lint import lint
from kpx_mcp.lookup.reading import get_entry, get_secret
from kpx_mcp.lookup.search import search
from kpx_mcp.storage.vault import vault


def test_import_spec(vault_env, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "creds.md").write_text(
        "# creds\n"
        "| use | user | pass | note |\n"
        "|---|---|---|---|\n"
        "| Linux default | `ig` | `" + SECRET + "` | all hosts |\n"
        "- root / `R00t-pw` on box\n"
        "Token: tok-ABC123 end\n"
        "-----BEGIN OPENSSH PRIVATE KEY-----\nabc\n-----END OPENSSH PRIVATE KEY-----\n")
    (src / "app.env").write_text("# x\nDB_PASSWORD='q-1'\nexport API_KEY=k-2\n")
    (src / "ca.key").write_bytes(b"KEYDATA")
    (src / "site.json").write_text('{"db": {"password": "j-3"}}')
    (src / "pass.txt").write_text("p-4\n")
    spec = {
        "base": str(src), "file": "creds.md",
        "entries": [
            {"path": "global/linux/ig", "username": {"line": 4, "cell": 2},
             "password": {"line": 4, "code": 2, "contains": "Linux default"},
             "notes": "used everywhere", "tags": ["ai-ok"]},
            {"path": "box/root", "username": "root",
             "password": {"line": 5, "after": "root / `"},
             "attributes": {"TOKEN": {"line": 6, "regex": r"Token: (\S+)"}},
             "protected": ["TOKEN"]},
            {"path": "app/env", "attributes": {
                "DB_PASSWORD": {"file": "app.env", "env": "DB_PASSWORD"},
                "API_KEY": {"file": "app.env", "env": "API_KEY"},
                "SSH_KEY": {"lines": [7, 9], "contains": "PRIVATE KEY"},
                "JSON_PW": {"file": "site.json", "json": "db.password"},
                "FILE_PW": {"file": "pass.txt", "whole": True, "strip": True}},
             "attachments": [{"file": "ca.key"}]},
        ]}
    sp = tmp_path / "spec.json"
    sp.write_text(json.dumps(spec))
    dry = import_spec(str(sp), dry_run=True)
    assert SECRET not in json.dumps(dry) and len(dry["entries"]) == 3
    r = import_spec(str(sp))
    assert r["counts"] == {"created": 3} and Path(r["backup"]).exists()
    assert SECRET not in json.dumps(r)
    assert get_secret("global/linux/ig")["value"] == SECRET
    assert get_secret("global/linux/ig", "username")["value"] == "ig"
    assert get_secret("box/root")["value"] == "R00t-pw"
    assert get_secret("kp://box/root#TOKEN")["value"] == "tok-ABC123"
    assert get_secret("kp://app/env#DB_PASSWORD")["value"] == "q-1"
    assert get_secret("kp://app/env#API_KEY")["value"] == "k-2"
    assert get_secret("kp://app/env#JSON_PW")["value"] == "j-3"
    assert get_secret("kp://app/env#FILE_PW")["value"] == "p-4"
    assert get_secret("kp://app/env#SSH_KEY")["value"].startswith("-----BEGIN OPENSSH")
    assert get_entry("app/env")["attachments"] == [{"name": "ca.key", "size": 7}]
    assert import_spec(str(sp))["counts"] == {"unchanged": 3}
    spec["entries"][0]["password"]["contains"] = "NOT THERE"
    sp.write_text(json.dumps(spec))
    with pytest.raises(KpxError, match="anchor"):
        import_spec(str(sp))
    assert SECRET not in log_text(vault_env) and "R00t-pw" not in log_text(vault_env)


def test_refs_hosts_keeagent_expiry_lint(vault_env, tmp_path):
    src = tmp_path / "s"
    src.mkdir()
    (src / "c.md").write_text(
        "pw: `" + SECRET + "`\nkey:\n-----BEGIN OPENSSH PRIVATE KEY-----\nx\n-----END OPENSSH PRIVATE KEY-----\n")
    spec = {"base": str(src), "file": "c.md", "entries": [
        {"path": "AMS/DHCP-1-A/SSH root", "username": {"ref": "Shared/DHCP root"},
         "password": {"ref": "Shared/DHCP root"}, "url": "ssh://root@192.0.2.10",
         "attributes": {"SSH_ALIAS": "AMS-DHCP-1A", "JUMP": "AMS/Jump host"}, "protected": [],
         "notes": "AMS DHCP", "tags": ["ai-ok"]},
        {"path": "LON/DHCP-1A/SSH root", "username": {"ref": "Shared/DHCP root"},
         "password": {"ref": "Shared/DHCP root"}, "url": "ssh://root@192.0.2.10",
         "attributes": {"HOSTS": "192.0.2.20"}, "protected": [], "notes": "LON", "tags": ["ai-ok"]},
        {"path": "Shared/DHCP root", "username": "root", "password": {"line": 1, "code": 1},
         "notes": "shared", "tags": ["ai-ok"], "expires": "2020-01-01"},
        {"path": "SSH Keys/test key", "notes": "k", "tags": ["ai-ok"],
         "attachments": [{"name": "id_test", "content": {"lines": [3, 5]}}],
         "ssh_agent": {"attachment": "id_test", "lifetime": 600}},
    ]}
    sp = tmp_path / "spec.json"
    sp.write_text(json.dumps(spec))
    r = import_spec(str(sp))
    assert r["counts"] == {"created": 4} and "warning_duplicate_secrets" not in r
    assert get_secret("AMS/DHCP-1-A/SSH root")["value"] == SECRET
    assert get_secret("kp://{LON/DHCP-1A/SSH root}#username")["value"] == "root"
    g = get_entry("AMS/DHCP-1-A/SSH root")
    assert g["refs"] == {"username": "Shared/DHCP root", "password": "Shared/DHCP root"}
    assert g["username"] == "root"
    out = tmp_path / "o.env"
    render_env(str(out), template="P=kp://{AMS/DHCP-1-A/SSH root}\nQ=kp://{Shared/DHCP root}\n")
    assert out.read_text().startswith(f"P={SECRET}\n")
    h = host("192.0.2.10")
    assert h["ambiguous"] and h["sites"] == ["AMS", "LON"]
    h = host("192.0.2.10", site="ams")
    assert h["count"] == 1 and h["hosts"][0]["logins"][0]["credential"]["password"] == "Shared/DHCP root"
    assert h["hosts"][0]["attributes"]["JUMP"] == "AMS/Jump host"
    assert host("ams-dhcp-1a")["hosts"][0]["host"] == "AMS/DHCP-1-A"
    assert host("192.0.2.20")["hosts"][0]["host"] == "LON/DHCP-1A"
    assert host("dhcp")["match"] == "partial"
    assert SECRET not in json.dumps(host("192.0.2.10"))
    e = get_entry("SSH Keys/test key")
    assert {a["name"] for a in e["attachments"]} == {"id_test", "KeeAgent.settings"}
    with vault() as kp:
        ent = find_entry(kp, "SSH Keys/test key")
        assert keeagent_attachment(ent) == "id_test"
    L = lint()
    assert {"path": "Shared/DHCP root", "on": "2020-01-01"} in L["expired"]
    assert L["broken_refs"] == [] and L["duplicate_secrets"] == []
    add_entry("Other/copy", password=SECRET, notes="x", tags=["t"])
    assert ["Shared/DHCP root", "Other/copy"] in lint()["duplicate_secrets"] or \
        ["Other/copy", "Shared/DHCP root"] in lint()["duplicate_secrets"]
    assert search("AMS-DHCP-1A")["count"] == 1
    add_entry("x/prot", password="p" * 10, attributes={"TOKEN": "findme-secret"}, protected=["TOKEN"])
    assert search("findme-secret")["count"] == 0
    assert import_spec(str(sp))["counts"] == {"unchanged": 4}


def test_import_refuses_kp_reference_values(vault_env, tmp_path):
    src = tmp_path / "doc.md"
    src.write_text("| host | `root` | `kp://{Shared/X}` |\n")
    spec = tmp_path / "s.json"
    spec.write_text(json.dumps({"base": str(tmp_path), "file": "doc.md", "entries": [
        {"path": "A/B", "username": {"line": 1, "code": 1}, "password": {"line": 1, "code": 2}}]}))
    with pytest.raises(KpxError, match="kp:// reference"):
        import_spec(str(spec))
