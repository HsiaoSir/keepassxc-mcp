import json
import os
from pathlib import Path

import pytest
from mcp import Client
from support import SECRET, log_text, posix_only

from kpx_mcp import cli
from kpx_mcp.config import load_config
from kpx_mcp.editing.attachments import attachment_export, attachment_import
from kpx_mcp.editing.entries import add_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.lookup.reading import get_entry
from kpx_mcp.lookup.search import search
from kpx_mcp.mcp_server import create_server

FILE_TOOLS = {"kp_attachment_import", "kp_import_spec", "kp_attachment_export", "kp_render_env", "kp_locate"}
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def allowed(vault_env, monkeypatch):
    directory = vault_env / "allowed"
    directory.mkdir()
    (vault_env / "outside.txt").write_text(SECRET, encoding="utf-8")
    source = vault_env / "a.txt"
    source.write_text("attached", encoding="utf-8")
    add_entry("A/e", password=SECRET)
    attachment_import("A/e", str(source))
    for name in ("KPX_MCP_WRITE", "KPX_MCP_REVEAL", "KPX_MCP_FILES"):
        monkeypatch.setenv(name, "1")
    monkeypatch.setenv("KPX_MCP_FILE_DIRS", str(directory))
    return directory


async def call(name, **arguments):
    async with Client(create_server(load_config())) as client:
        result = await client.call_tool(name, arguments)
        return result.structured_content if not result.is_error else result.content[0].text


async def tools():
    async with Client(create_server(load_config())) as client:
        return {tool.name: tool for tool in (await client.list_tools()).tools}


def spec(directory, file):
    path = directory / "spec.json"
    path.write_text(json.dumps({"entries": [{"path": "A/new", "password": "x" * 9, "attributes": {
        "content": {"file": str(file), "whole": True}}}]}), encoding="utf-8")
    return str(path)


async def test_file_tools_need_their_own_permission(allowed, monkeypatch):
    assert FILE_TOOLS <= set(await tools())
    monkeypatch.setenv("KPX_MCP_FILES", "0")
    assert not FILE_TOOLS & set(await tools())
    monkeypatch.setenv("KPX_MCP_FILES", "1")
    monkeypatch.delenv("KPX_MCP_WRITE")
    assert FILE_TOOLS & set(await tools()) == {"kp_attachment_export", "kp_render_env", "kp_locate"}


@pytest.mark.parametrize("directories", [None, "", "relative/path"])
async def test_file_permission_without_a_usable_directory_is_an_error(allowed, monkeypatch, directories):
    if directories is None:
        monkeypatch.delenv("KPX_MCP_FILE_DIRS")
    else:
        monkeypatch.setenv("KPX_MCP_FILE_DIRS", directories)
    with pytest.raises(KpxError, match="KPX_MCP_FILE_DIRS"):
        load_config()


async def test_files_inside_the_directory_work(allowed):
    (allowed / "in.txt").write_text("content", encoding="utf-8")
    ref = "kp://{A/e}"
    assert (await call("kp_render_env", output_path=str(allowed / "sub" / "o"), template=ref))["count"] == 1
    assert (allowed / "sub" / "o").read_text(encoding="utf-8") == SECRET
    assert (await call("kp_attachment_export", ref="A/e", dest_path=str(allowed)))["size"] == 8
    assert (await call("kp_attachment_import", ref="A/e", file_path=str(allowed / "in.txt")))["size"] == 7
    assert (await call("kp_import_spec", spec_path=spec(allowed, allowed / "in.txt")))["counts"] == {"created": 1}
    assert (await call("kp_locate", paths=[str(allowed)]))["files"] == 3


def escapes(allowed):
    outside = allowed.parent / "outside.txt"
    return [str(outside), str(allowed / ".." / "outside.txt"), str(allowed / ".." / "allowed" / "x"),
            str(allowed.parent / "allowed-too" / "x"), "relative.txt"]


async def test_paths_outside_the_directory_are_refused(allowed):
    before = {path.name for path in allowed.parent.iterdir()}
    database = load_config().db.read_bytes()
    for path in escapes(allowed):
        for answer in (await call("kp_render_env", output_path=path, template="x", overwrite=True),
                       await call("kp_render_env", output_path=str(allowed / "o"), template_path=path),
                       await call("kp_attachment_export", ref="A/e", dest_path=path, overwrite=True),
                       await call("kp_attachment_import", ref="A/e", file_path=path),
                       await call("kp_import_spec", spec_path=path),
                       await call("kp_import_spec", spec_path=spec(allowed, path)),
                       await call("kp_locate", paths=[path])):
            assert "KPX_MCP_FILE_DIRS" in answer and SECRET not in answer
    assert {path.name for path in allowed.parent.iterdir()} == before
    assert (allowed.parent / "outside.txt").read_text(encoding="utf-8") == SECRET
    assert not (allowed / "o").exists() and load_config().db.read_bytes() == database


@posix_only
async def test_symbolic_links_do_not_lead_outside(allowed):
    outside = allowed.parent / "outside.txt"
    (allowed / "file").symlink_to(outside)
    (allowed / "directory").symlink_to(allowed.parent, target_is_directory=True)
    (allowed / "a.txt").symlink_to(allowed.parent / "created.txt")
    for path in (allowed / "file", allowed / "directory" / "outside.txt"):
        for answer in (await call("kp_render_env", output_path=str(path), template="x", overwrite=True),
                       await call("kp_attachment_import", ref="A/e", file_path=str(path)),
                       await call("kp_import_spec", spec_path=spec(allowed, path)),
                       await call("kp_locate", paths=[str(path)])):
            assert "KPX_MCP_FILE_DIRS" in answer
    assert "KPX_MCP_FILE_DIRS" in await call("kp_attachment_export", ref="A/e", dest_path=str(allowed), overwrite=True)
    found = await call("kp_locate", paths=[str(allowed)], recursive=True)
    assert {r["file"]: r["status"] for r in found["results"]}[str(allowed / "file")] == "skipped-not-allowed"
    assert outside.read_text(encoding="utf-8") == SECRET and not (allowed.parent / "created.txt").exists()


async def test_the_database_and_its_files_are_never_touched(allowed, monkeypatch):
    monkeypatch.setenv("KPX_MCP_FILE_DIRS", str(allowed.parent))
    config = load_config()
    lock = config.db.with_name(f".{config.db.name}.kpx-lock")
    log = next(config.log_file.parent.iterdir())
    for path in (config.db, config.keyfile, lock, log, next((config.backup_dir / "previous").iterdir()),
                 config.backup_dir / "new", Path.home() / ".config" / "kpx" / "config.json"):
        before = path.read_bytes() if path.exists() and path != log else None
        assert "belongs to the database" in await call("kp_render_env", output_path=str(path), template="x",
                                                       overwrite=True)
        assert "belongs to the database" in await call("kp_attachment_import", ref="A/e", file_path=str(path))
        assert before is None or path.read_bytes() == before


async def test_rendering_does_not_overwrite_by_default(allowed):
    target = allowed / "o"
    target.write_text("mine", encoding="utf-8")
    assert "exists" in await call("kp_render_env", output_path=str(target), template="x")
    assert target.read_text(encoding="utf-8") == "mine"
    assert "written" in await call("kp_render_env", output_path=str(target), template="x", overwrite=True)


async def test_the_command_line_is_not_limited(allowed, capsys):
    outside = allowed.parent / "cli-out"
    template = allowed.parent / "t"
    template.write_text("kp://{A/e}", encoding="utf-8")
    assert cli.main(["render", str(template), str(outside)]) == 0
    assert outside.read_text(encoding="utf-8") == SECRET


async def test_tools_that_can_replace_data_are_marked(allowed):
    offered = await tools()
    destructive = {name for name, tool in offered.items() if tool.annotations.destructive_hint}
    assert destructive == {"kp_set", "kp_delete", "kp_attachment_import", "kp_attachment_export", "kp_render_env",
                           "kp_import_spec"}
    assert not any(offered[name].annotations.read_only_hint for name in destructive)


async def test_instructions_describe_what_is_allowed(allowed, monkeypatch):
    async with Client(create_server(load_config())) as client:
        text = client.instructions
    assert "kp_get_entry never" not in text and "reveal=true" in text and str(allowed) in text
    for name in ("KPX_MCP_REVEAL", "KPX_MCP_FILES"):
        monkeypatch.delenv(name)
    async with Client(create_server(load_config())) as client:
        assert "reveal=true" not in client.instructions and str(allowed) not in client.instructions


@pytest.mark.parametrize("name", ["../../escaped.txt", "/escaped.txt", "..", ".", "a/b", "..\\escaped.txt",
                                  "C:\\escaped.txt", "C:escaped.txt", "\\\\host\\share", "x\n.txt", "NUL", "con.txt",
                                  "name.", "a:b"])
async def test_unsafe_attachment_names_are_not_used(vault_env, name):
    source = vault_env / "source"
    source.write_text("data", encoding="utf-8")
    add_entry("A/e", password="p" * 10)
    attachment_import("A/e", str(source), name=name)
    target = vault_env / "x" / "y"
    target.mkdir(parents=True)
    before = {path.name for path in vault_env.rglob("*")}
    with pytest.raises(KpxError, match="cannot be used as a file name"):
        attachment_export("A/e", str(target), overwrite=True)
    assert {path.name for path in vault_env.rglob("*")} == before
    assert attachment_export("A/e", str(target / "chosen.txt"))["size"] == 4


async def test_ordinary_attachment_names_still_work(vault_env):
    source = vault_env / "source"
    source.write_text("data", encoding="utf-8")
    add_entry("A/e", password="p" * 10)
    for name in ("報告 1.pdf", ".env", "id_ed25519", "a..b", "console.txt"):
        attachment_import("A/e", str(source), name=name)
        (vault_env / "out").mkdir(exist_ok=True)
        assert attachment_export("A/e", str(vault_env / "out"), name=name)["size"] == 4
        assert (vault_env / "out" / name).exists()


async def test_references_outside_the_groups_cannot_be_written(vault_env, monkeypatch, tmp_path):
    victim = add_entry("Private/root", username="hidden-user", password=SECRET)
    friend = add_entry("Work/shared", username="u", password="f" * 10)
    add_entry("Work/e", password="p" * 10)
    outside, inside = victim["uuid"].upper(), friend["uuid"].upper()
    for name in ("KPX_MCP_WRITE", "KPX_MCP_REVEAL"):
        monkeypatch.setenv(name, "1")
    monkeypatch.setenv("KPX_MCP_GROUPS", "Work")
    before = load_config().db.read_bytes()
    values = [f"{{REF:P@I:{outside}}}", f"{{ref:p@i:{outside.lower()}}}", f"x {{REF:U@I:{outside}}} y",
              "{REF:P@T:root}", "{REF:P@I:" + "0" * 32 + "}", "{REF:P@I:"]
    for value in values:
        answers = [await call("kp_add", path="Work/new", password=value),
                   *[await call("kp_set", refs=["Work/e"], **{field: value})
                     for field in ("title", "username", "password", "url", "notes", "otp")],
                   await call("kp_set", refs=["Work/e"], attributes={"a": value})]
        for answer in answers:
            assert "reference" in answer and "Private" not in answer and "root" not in answer.replace(value, "")
    assert load_config().db.read_bytes() == before
    result = await call("kp_set", refs=["Work/e"], password=f"{{REF:P@I:{inside}}}")
    assert result["updated"] and (await call("kp_get_secret", ref="Work/e"))["value"] == "f" * 10
    assert "Private" not in log_text(vault_env).split("request_failed", 1)[1]


async def test_references_outside_the_groups_are_not_followed(vault_env, monkeypatch, tmp_path):
    victim = add_entry("Private/root", username="hidden-user", password=SECRET, url="ssh://192.0.2.9")
    outside = victim["uuid"].upper()
    add_entry("Work/link", username=f"{{REF:U@I:{outside}}}", password=f"{{REF:P@I:{outside}}}", url="ssh://192.0.2.1")
    middle = get_entry("Work/link")["uuid"].upper()
    add_entry("Work/chain", username=f"{{REF:U@I:{middle}}}", password=f"{{REF:P@I:{middle}}}")
    assert get_entry("Work/link")["refs"]["password"] == "Private/root"
    monkeypatch.setenv("KPX_MCP_REVEAL", "1")
    monkeypatch.setenv("KPX_MCP_FILES", "1")
    monkeypatch.setenv("KPX_MCP_FILE_DIRS", str(tmp_path))
    monkeypatch.setenv("KPX_MCP_GROUPS", "Work")
    before = len(log_text(vault_env))
    answers = [await call(name, **arguments) for name, arguments in (
        ("kp_get_secret", {"ref": "Work/link"}), ("kp_get_secret", {"ref": "Work/link", "field": "username"}),
        ("kp_get_secret", {"ref": "Work/chain"}), ("kp_get_entry", {"ref": "Work/link", "reveal": True}),
        ("kp_get_entry", {"ref": "Work/chain", "reveal": True}), ("kp_search", {}), ("kp_lint", {}),
        ("kp_host", {"query": "192.0.2.1"}),
        ("kp_render_env", {"output_path": str(tmp_path / "o"), "template": "kp://{Work/link}"}))]
    text = json.dumps(answers) + log_text(vault_env)[before:]
    assert not any(hidden in text for hidden in (SECRET, "hidden-user", "Private"))
    assert not (tmp_path / "o").exists() and "outside the allowed groups" in answers[0]
    assert search()["total"] == 3


async def test_paths_with_the_platform_separator(allowed, monkeypatch):
    second = allowed.parent / "second"
    second.mkdir()
    monkeypatch.setenv("KPX_MCP_FILE_DIRS", os.pathsep.join([str(allowed), str(second)]))
    assert "written" in await call("kp_render_env", output_path=str(second / "o"), template="x")
