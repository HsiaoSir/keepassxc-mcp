import json
from pathlib import Path

from support import log_text

from kpx_mcp.editing.attachments import attachment_import
from kpx_mcp.editing.entries import add_entry
from kpx_mcp.locating.scan import locate


def test_locate(vault_env, tmp_path):
    add_entry("Shared/DB", username="u", password="S3cret-value-123",
                   attributes={"API_TOKEN": "tok-abcdef-987654"}, protected=["API_TOKEN"])
    key = tmp_path / "id_x"
    key.write_text("-----BEGIN OPENSSH PRIVATE KEY-----\nAAAA\n-----END OPENSSH PRIVATE KEY-----\n")
    add_entry("SSH Keys/id_x", password="")
    attachment_import("SSH Keys/id_x", str(key))
    env = tmp_path / "app.env"
    env.write_text("DB_PASSWORD='S3cret-value-123'\nTOKEN=tok-abcdef-987654\n"
                   "OTHER_SECRET=not-in-vault-xyz\nHOST=db.local\n"
                   "REF=kp://{Shared/DB}\nBAD=kp://{Shared/Nope}\n")
    clean = tmp_path / "doc.md"
    clean.write_text("PASSWORD=kp://{Shared/DB}#API_TOKEN\n")
    r = locate([str(tmp_path)])
    by = {Path(x["file"]).name: x for x in r["results"]}
    assert by["id_x"]["status"] == "vaulted" and by["id_x"]["vault"] == ["SSH Keys/id_x[id_x]"]
    e = by["app.env"]
    assert e["status"] == "broken-ref"
    assert {f["line"]: f["vault"][0] for f in e["found"]} == {1: "Shared/DB#password", 2: "Shared/DB#API_TOKEN"}
    assert e["unvaulted_keys"] == [{"line": 3, "key": "OTHER_SECRET"}]
    assert [x["ok"] for x in e["refs"]] == [True, False]
    assert by["doc.md"]["status"] == "no-secrets-detected" and by["doc.md"]["refs"][0]["ok"]
    dump = json.dumps(r)
    assert "S3cret" not in dump and "tok-abc" not in dump and "not-in-vault" not in dump
    assert "S3cret" not in log_text(tmp_path)
    only = locate([str(tmp_path)], only_problems=True)
    assert [Path(x["file"]).name for x in only["results"]] == ["app.env"]


def test_locate_yaml_and_placeholders(vault_env, tmp_path):
    add_entry("Shared/AD", username="u", password="Ad-Pass-2026!")
    y = tmp_path / "c.yaml"
    y.write_text("ad:\n  password: &ad_pass Ad-Pass-2026!\n  other: *ad_pass\n"
                 "x: { password: *ad_pass }\nANTHROPIC_API_KEY=sk-ant-...\nKeywords: foo bar baz\n"
                 "MAX_TOKENS=1024000\nDOC=kp://{<站>/<主機>}\n", encoding="utf-8")
    r = locate([str(y)])["results"][0]
    assert r["status"] == "vaulted" and r["found"][0]["vault"] == ["Shared/AD#password"]
    assert "unvaulted_keys" not in r and "refs" not in r


def test_locate_secret_files_and_code(vault_env, tmp_path):
    d = tmp_path / "proj" / "secrets"
    d.mkdir(parents=True)
    (d / "db-password").write_text("Unstored-Value-42\n")
    (tmp_path / "proj" / "app.js").write_text("const password = makePass(x)\n")
    nm = tmp_path / "proj" / "node_modules" / "x"
    nm.mkdir(parents=True)
    (nm / "a.env").write_text("TOKEN=abcdefghijkl\n")
    r = locate([str(tmp_path / "proj")], recursive=True)
    by = {Path(x["file"]).name: x for x in r["results"]}
    assert by["db-password"]["status"] == "unvaulted" and by["db-password"]["unvaulted_value"]
    assert by["app.js"]["status"] == "no-secrets-detected"
    assert "a.env" not in by and r["files"] == 2


def test_locate_ignores_templates_and_expressions(vault_env, tmp_path):
    f = tmp_path / "k.conf"
    f.write_text('"password": "__KEA_DB_PASSWORD__",\nPASS="$(cat /run/x)"\nsecret: 請輸入密碼的提示文字\n'
                 'TOKEN=@@TOKEN@@\nDB_PASSWORD=Real-Looking-123\n', encoding="utf-8")
    r = locate([str(f)])["results"][0]
    assert r["unvaulted_keys"] == [{"line": 5, "key": "DB_PASSWORD"}]


def test_example_references_in_documents_are_not_broken(vault_env, tmp_path):
    guide = tmp_path / "guide.md"
    guide.write_text("Use kp://{Group/Title}#FIELD, kp://Group/Sub/Title or kp://{<group>/<title>}\n", encoding="utf-8")
    assert "refs" not in locate(str(guide))["results"][0]
    guide.write_text("PASSWORD=kp://{Group/Titles}\n", encoding="utf-8")
    assert locate(str(guide))["results"][0]["status"] == "broken-ref"
