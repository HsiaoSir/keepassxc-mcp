import json
import os
from pathlib import Path

import pytest
from support import SECRET, log_text

from kpx_mcp import cli
from kpx_mcp.editing.entries import add_entry, set_entry
from kpx_mcp.entries.references import find_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.importing.spec import import_spec
from kpx_mcp.lookup.lint import lint
from kpx_mcp.lookup.reading import get_entry, get_secret
from kpx_mcp.lookup.search import search
from kpx_mcp.storage.vault import vault

SEED = "JBSWY3DPEHPK3PXP" * 2


def history(path):
    with vault() as kp:
        return len(find_entry(kp, path).history)


def database():
    return Path(os.environ["KPX_DB"]).read_bytes()


def write_spec(tmp_path, entries, **settings):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"base": str(tmp_path), "entries": entries, **settings}), encoding="utf-8")
    return str(spec)


def test_importing_the_same_again_changes_nothing(vault_env, tmp_path):
    entry = {"path": "A/b", "username": "u", "password": {"literal": SECRET}, "otp": SEED, "tags": ["x", "y"],
             "attributes": {"KEY": "k"}, "protected": ["KEY"], "expires": "2031-01-01",
             "attachments": [{"name": "n", "content": {"literal": "c"}}]}
    spec = write_spec(tmp_path, [entry])
    import_spec(spec)
    before = database()
    for _ in range(3):
        result = import_spec(spec)
        assert result["counts"] == {"unchanged": 1} and result["backup"] is None
    assert history("A/b") == 0 and database() == before
    entry["username"] = "v"
    assert import_spec(write_spec(tmp_path, [entry]))["entries"][0]["changed"] == ["username"]
    assert history("A/b") == 1


def test_setting_the_same_again_changes_nothing(vault_env):
    add_entry("A/b", username="u", password=SECRET, tags=["x", "y"], attributes={"K": "v"})
    add_entry("A/c", username="u", password=SECRET + "2", tags=["x", "y"])
    before, modified = database(), get_entry("A/b")["mtime"]
    result = set_entry(["A/b", "A/c"], username="u", tags=["y", "x"], move_to="A", notes="", otp="")
    assert [r["changed"] for r in result["updated"]] == [[], []] and result["backup"] is None
    assert history("A/b") == 0 and database() == before and get_entry("A/b")["mtime"] == modified
    set_entry("A/b", username="v")
    set_entry("A/b", username="v")
    assert history("A/b") == 1 and database() != before


def test_only_changed_entries_get_a_history_version(vault_env):
    add_entry("A/b", username="u", password=SECRET)
    add_entry("A/c", username="v", password=SECRET + "2")
    assert set_entry(["A/b", "A/c"], username="v")["backup"]
    assert (history("A/b"), history("A/c")) == (1, 0)


def test_a_single_string_is_one_tag(vault_env, tmp_path):
    spec = write_spec(tmp_path, [{"path": "A/b", "password": "p1", "tags": "ai-ok",
                                  "attributes": {"KEY": "k"}, "protected": "KEY"}])
    import_spec(spec)
    assert get_entry("A/b")["tags"] == ["ai-ok"] and get_entry("A/b")["attributes"] == {"KEY": "********"}
    set_entry("A/b", tags="other")
    assert get_entry("A/b")["tags"] == ["other"]


@pytest.mark.parametrize("tags", ["a;b", ["a,b"], [5], {"a": 1}, 7])
def test_impossible_tags_are_an_error(vault_env, tmp_path, tags):
    with pytest.raises(KpxError, match="tag"):
        import_spec(write_spec(tmp_path, [{"path": "A/b", "password": "p1", "tags": tags}]))
    assert search()["count"] == 0


def test_a_file_in_another_encoding_stops_the_import(vault_env, tmp_path, capsys):
    (tmp_path / "old.txt").write_bytes("PW=gen\xe9ral-S3cret\n".encode("latin-1"))
    locator = {"file": "old.txt", "env": "PW"}
    entries = [{"path": "A/first", "password": "p1"}, {"path": "A/b", "password": locator}]
    before = database()
    for dry_run in ([], ["--dry-run"]):
        assert cli.main(["import", write_spec(tmp_path, entries), *dry_run]) == 1
        message = json.loads(capsys.readouterr().err)["error"]
        assert "old.txt" in message and "utf-8" in message and "encoding" in message
        assert "S3cret" not in message + log_text(vault_env)
    assert database() == before and search()["count"] == 0
    import_spec(write_spec(tmp_path, entries, encoding="latin-1"))
    assert get_secret("A/b")["value"] == "gen\xe9ral-S3cret"
    entries[1]["path"], locator["encoding"] = "A/c", "cp1252"
    import_spec(write_spec(tmp_path, entries))
    assert get_secret("A/c")["value"] == "gen\xe9ral-S3cret"


@pytest.mark.parametrize("encoding", ["no-such", "rot13", 5])
def test_an_unknown_encoding_is_an_error(vault_env, tmp_path, encoding):
    (tmp_path / "f").write_text("x", encoding="utf-8")
    with pytest.raises(KpxError, match="encoding"):
        import_spec(write_spec(tmp_path, [{"path": "A/b", "password": {"file": "f", "whole": True}}],
                               encoding=encoding))


def test_a_spec_in_another_encoding_is_an_error(vault_env, tmp_path):
    (tmp_path / "spec.json").write_bytes(b'{"entries": [{"path": "A/\xe9"}]}')
    with pytest.raises(KpxError, match="spec.json is not valid utf-8"):
        import_spec(str(tmp_path / "spec.json"))


def test_doctor_fails_when_a_check_fails(vault_env, monkeypatch, capsys):
    assert cli.main(["doctor"]) == 0 and json.loads(capsys.readouterr().out)["ok"]
    monkeypatch.setenv("KPX_DB", str(vault_env / "missing.kdbx"))
    with pytest.raises(SystemExit) as stopped:
        cli.main(["doctor"])
    assert stopped.value.code == 1
    assert not json.loads(capsys.readouterr().out)["ok"]


def test_lint_lists_only_real_problems_by_default(vault_env, capsys):
    add_entry("Site/Box/a", password=SECRET)
    add_entry("Site/Box/b", password=SECRET)
    report = lint()
    assert set(report) == {"counts", "broken_refs", "duplicate_secrets", "expired", "expiring", "hint"}
    assert report["counts"]["missing_notes"] == report["counts"]["missing_tags"] == 2
    assert report["counts"]["site_login_without_url"] == 2 and len(report["duplicate_secrets"]) == 1
    assert lint(hygiene=True)["missing_notes"] == ["Site/Box/a", "Site/Box/b"]
    assert cli.main(["lint", "--hygiene"]) == 0
    assert "missing_tags" in json.loads(capsys.readouterr().out)


NAMES = ['say "hi"', "it's", "both \" and '", 'x"]/../Value | //Value["', "a/b]", "&<>"]


@pytest.mark.parametrize("name", NAMES)
def test_attribute_names_with_quotes_work_everywhere(vault_env, tmp_path, name):
    add_entry("A/b", password="p" * 10, attributes={name: SECRET, "plain": "seen"}, protected=[name])
    assert search("seen")["count"] == 1 and search(SECRET)["count"] == 0
    assert get_entry("A/b")["attributes"] == {name: "********", "plain": "seen"}
    assert get_secret("A/b", name)["value"] == SECRET
    set_entry("A/b", attributes={name: "new value"})
    assert get_entry("A/b")["attributes"][name] == "********" and get_secret("A/b", name)["value"] == "new value"
    set_entry("A/b", unprotected=[name])
    assert get_entry("A/b")["attributes"][name] == "new value"
    assert lint()["counts"]["broken_refs"] == 0
    set_entry("A/b", delete_attributes=[name])
    assert get_entry("A/b")["attributes"] == {"plain": "seen"} and history("A/b") == 3


@pytest.mark.parametrize("name", NAMES)
def test_other_text_with_quotes_works(vault_env, tmp_path, name):
    title = name.replace("/", "-")
    add_entry(f"{title}/{title}", username=name, password=name, url=name, notes=name, tags=[title], otp=SEED)
    file = tmp_path / "f"
    file.write_bytes(b"data")
    from kpx_mcp.editing.attachments import attachment_export, attachment_import

    attachment_import(f"{title}/{title}", str(file), name=name)
    attachment_export(f"{title}/{title}", str(tmp_path / "out"), name=name)
    assert (tmp_path / "out").read_bytes() == b"data"
    assert search(name, group=title, tag=title)["count"] == 1 and get_secret(f"{title}/{title}")["value"] == name
    set_entry(f"{title}/{title}", move_to=f"{title}/sub")
    assert search(name, group=f"{title}/sub")["count"] == 1
