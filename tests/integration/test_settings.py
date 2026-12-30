import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters, stdio_client
from support import SECRET, is_private, log_text, posix_only

from kpx_mcp import cli

FORMER = {"KPX_DB", "KPX_KEYFILE"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def home(vault_env, monkeypatch):
    for name in FORMER:
        monkeypatch.delenv(name)
    (vault_env / "home").mkdir(exist_ok=True)
    return vault_env / "home"


@pytest.fixture
def existing(vault_env):
    return vault_env / "v" / "test.kdbx", vault_env / "k" / "test.key"


def settings_file(home) -> Path:
    return home / ".config" / "kpx" / "config.json"


def write_settings(home, content) -> None:
    settings_file(home).parent.mkdir(parents=True, exist_ok=True)
    text = content if isinstance(content, str) else json.dumps(content)
    settings_file(home).write_text(text, encoding="utf-8")


def kpx(capsys, *arguments):
    try:
        code = cli.main([str(a) for a in arguments])
    except SystemExit as stopped:
        code = stopped.code
    captured = capsys.readouterr()
    return code, json.loads(captured.out or captured.err)


def split_command(message):
    command = message.partition("to use it, run: ")[2]
    if os.name == "nt":
        return [word.strip('"') for word in command.split()][1:]
    return shlex.split(command)[1:]


@pytest.mark.parametrize("command", [
    ["search"], ["get", "A/b"], ["add", "A/b"], ["rm", "A/b"], ["lint"], ["host", "x"], ["login", "--stdin"],
    ["logout"], ["init"], ["run", "--env", "A=kp://A/b", "--", "true"]], ids=lambda command: command[0])
def test_without_a_database_every_command_says_how_to_set_one(home, capsys, monkeypatch, tmp_path, command):
    monkeypatch.setattr("sys.stdin", (tmp_path / "in").open("w+", encoding="utf-8"))
    sys.stdin.write("x\n")
    sys.stdin.seek(0)
    code, answer = kpx(capsys, *command)
    assert code == 1
    assert "no database is configured" in answer["error"]
    assert "kpx config" in answer["error"] and "kpx init" in answer["error"] and "KPX_DB" in answer["error"]
    assert not (home / "Vaults").exists() and not (home / ".config").exists()


def test_the_former_location_is_offered_but_not_used(home, existing, capsys):
    database, keyfile = home / "Vaults" / "ai.kdbx", home / ".config" / "kpx" / "ai.key"
    for source, target in zip(existing, (database, keyfile), strict=True):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
    before = database.read_bytes()
    code, answer = kpx(capsys, "search")
    assert code == 1 and not settings_file(home).exists()
    command = split_command(answer["error"])
    assert command == ["config", str(database), "--keyfile", str(keyfile)]
    assert kpx(capsys, *command)[0] == 0
    assert kpx(capsys, "search") == (0, {"count": 0, "total": 0, "entries": []})
    assert database.read_bytes() == before


def test_a_missing_key_file_setting_names_the_former_key_file(home, existing, capsys, monkeypatch):
    keyfile = home / ".config" / "kpx" / "ai.key"
    keyfile.parent.mkdir(parents=True)
    keyfile.write_bytes(existing[1].read_bytes())
    monkeypatch.setenv("KPX_DB", str(existing[0]))
    code, answer = kpx(capsys, "search")
    assert code == 1
    assert split_command(answer["error"]) == ["config", str(existing[0]), "--keyfile", str(keyfile)]


def test_config_uses_an_existing_database_without_changing_it(home, existing, capsys, vault_env):
    database, keyfile = existing
    before = (database.read_bytes(), database.stat().st_mtime_ns, sorted(database.parent.iterdir()))
    code, answer = kpx(capsys, "config", database, "--keyfile", keyfile, "--backup-dir", vault_env / "kept")
    assert code == 0 and answer["settings"]["database"] == {"value": str(database),
                                                            "source": str(settings_file(home))}
    assert (database.read_bytes(), database.stat().st_mtime_ns, sorted(database.parent.iterdir())) == before
    assert is_private(settings_file(home))
    assert kpx(capsys, "add", "A/b")[0] == 0 and kpx(capsys, "rm", "A/b")[0] == 0
    assert list((vault_env / "kept").glob("*.kdbx"))
    assert '"op": "settings_saved"' in log_text(vault_env)


def test_config_refuses_missing_files_and_saves_nothing(home, existing, capsys, vault_env):
    code, answer = kpx(capsys, "config", vault_env / "typo.kdbx")
    assert code == 1 and "no database at" in answer["error"] and "kpx init" in answer["error"]
    code, answer = kpx(capsys, "config", existing[0], "--keyfile", vault_env / "typo.key")
    assert code == 1 and "no key file at" in answer["error"]
    assert not settings_file(home).exists() and not (vault_env / "typo.kdbx").exists()


def test_config_keeps_the_other_settings_unless_the_database_changes(home, existing, capsys, vault_env):
    kpx(capsys, "config", existing[0], "--keyfile", existing[1])
    kpx(capsys, "config", "--backup-dir", vault_env / "kept")
    kpx(capsys, "config", existing[0])
    assert set(json.loads(settings_file(home).read_text(encoding="utf-8"))) == {"database", "keyfile", "backup_dir"}
    kpx(capsys, "config", "--keyfile", "")
    assert set(json.loads(settings_file(home).read_text(encoding="utf-8"))) == {"database", "backup_dir"}
    other = vault_env / "other.kdbx"
    other.write_bytes(existing[0].read_bytes())
    kpx(capsys, "config", other)
    assert json.loads(settings_file(home).read_text(encoding="utf-8")) == {"database": str(other)}


def test_relative_paths_are_saved_as_absolute_ones(home, existing, capsys, monkeypatch):
    monkeypatch.chdir(existing[0].parent)
    kpx(capsys, "config", existing[0].name)
    saved = Path(json.loads(settings_file(home).read_text(encoding="utf-8"))["database"])
    assert saved.is_absolute() and saved.samefile(existing[0])


def test_the_environment_wins_over_the_file(home, existing, capsys, monkeypatch, vault_env):
    write_settings(home, {"database": str(existing[0]), "keyfile": str(vault_env / "wrong.key"),
                          "backup_dir": str(vault_env / "from-file")})
    monkeypatch.setenv("KPX_KEYFILE", str(existing[1]))
    monkeypatch.setenv("KPX_BACKUP_DIR", str(vault_env / "from-environment"))
    assert kpx(capsys, "search")[0] == 0
    settings = kpx(capsys, "doctor")[1]["settings"]
    assert settings["database"] == {"value": str(existing[0]), "source": str(settings_file(home))}
    assert settings["keyfile"] == {"value": str(existing[1]), "source": "KPX_KEYFILE"}
    assert settings["backup_dir"] == {"value": str(vault_env / "from-environment"), "source": "KPX_BACKUP_DIR"}
    assert settings["mcp_write"] == {"value": False, "source": "default"}


def test_another_database_from_the_environment_does_not_get_the_key_of_the_first(home, existing, capsys, monkeypatch,
                                                                                vault_env):
    write_settings(home, {"database": str(existing[0]), "keyfile": str(existing[1])})
    monkeypatch.setenv("KPX_DB", str(vault_env / "other.kdbx"))
    assert kpx(capsys, "config")[1]["settings"]["keyfile"] == {"value": None, "source": "not set"}


@pytest.mark.parametrize(("content", "message"), [
    ('{"database": ', "not valid JSON"),
    ("[]", "one JSON object"),
    ('{"databse": "/x"}', "unknown setting 'databse'"),
    ({"database": "relative.kdbx"}, "absolute path"),
    ({"database": 5}, "absolute path"),
    ('{"keyfile": "/a", "keyfile": "/b"}', "twice"),
    ({"password": SECRET}, "must not hold a password"),
    ({"KPX_PASSWORD": SECRET}, "must not hold a password"),
    ({"mcp_write": True}, "environment of the MCP server"),
    ({"KPX_MCP_REVEAL": "1"}, "environment of the MCP server"),
    ({"mcp_groups": ["A"]}, "environment of the MCP server"),
])
def test_a_wrong_settings_file_is_an_error(home, capsys, monkeypatch, content, message):
    write_settings(home, content)
    for command in (["search"], ["doctor"], ["config"]):
        code, answer = kpx(capsys, *command)
        assert code == 1 and message in answer["error"] and str(settings_file(home)) in answer["error"]
        assert SECRET not in json.dumps(answer)


def test_a_settings_file_that_is_not_text_is_an_error(home, capsys):
    settings_file(home).parent.mkdir(parents=True)
    settings_file(home).write_bytes(b"\xff\xfe\x00")
    code, answer = kpx(capsys, "search")
    assert code == 1 and "cannot be read" in answer["error"]


def test_init_creates_and_remembers_a_database(home, capsys, monkeypatch, vault_env):
    database = vault_env / "fresh" / "own.kdbx"
    monkeypatch.setattr("getpass.getpass", lambda prompt: SECRET)
    code, answer = kpx(capsys, "init", database, "--password")
    assert code == 0 and answer["created"] == [str(database)] and answer["settings"]["saved"]
    assert kpx(capsys, "search")[0] == 0
    assert SECRET not in settings_file(home).read_text(encoding="utf-8") + json.dumps(answer) + log_text(vault_env)


def test_init_with_a_key_file(home, capsys, vault_env):
    database, keyfile = vault_env / "fresh" / "own.kdbx", vault_env / "keys" / "own.key"
    code, answer = kpx(capsys, "init", database, "--keyfile", keyfile)
    assert code == 0 and answer["created"] == [str(keyfile), str(database)]
    assert is_private(keyfile) and kpx(capsys, "search")[0] == 0


def test_init_needs_a_way_to_unlock_and_never_replaces_anything(home, existing, capsys, vault_env):
    code, answer = kpx(capsys, "init", vault_env / "fresh.kdbx")
    assert code == 1 and "--password" in answer["error"] and "--keyfile" in answer["error"]
    before = existing[0].read_bytes()
    code, answer = kpx(capsys, "init", existing[0], "--keyfile", existing[1])
    assert code == 1 and "kpx config" in answer["error"] and existing[0].read_bytes() == before
    kpx(capsys, "config", existing[0], "--keyfile", existing[1])
    code, answer = kpx(capsys, "init", vault_env / "second.kdbx", "--keyfile", vault_env / "second.key")
    assert code == 0 and not answer["settings"]["saved"] and str(existing[0]) in answer["settings"]["reason"]
    assert json.loads(settings_file(home).read_text(encoding="utf-8"))["database"] == str(existing[0])


@posix_only
def test_a_linked_settings_file_stays_a_link(home, existing, capsys, vault_env):
    write_settings(home, {})
    real = vault_env / "dotfiles.json"
    settings_file(home).rename(real)
    settings_file(home).symlink_to(real)
    kpx(capsys, "config", existing[0])
    assert settings_file(home).is_symlink() and str(existing[0]) in real.read_text(encoding="utf-8")


def test_doctor_explains_a_missing_database(home, capsys):
    code, report = kpx(capsys, "doctor")
    assert code == 1 and not report["ok"] and report["settings"]["database"] == {"value": None, "source": "not set"}
    assert "kpx config" in {check["check"]: check["detail"] for check in report["checks"]}["database"]


async def ask_server(home, vault_env, tool, arguments, **environment):
    server = StdioServerParameters(
        command=sys.executable, args=["-m", "kpx_mcp.mcp_server"],
        env={**{name: value for name, value in os.environ.items() if not name.startswith("KPX_")},
             "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring",
             "KPX_STATE_DIR": str(vault_env / "state"), **environment})
    async with Client(stdio_client(server)) as client:
        names = {tool.name for tool in (await client.list_tools()).tools}
        answer = await client.call_tool(tool, arguments)
        return client.instructions or "", names, answer.is_error, answer.content[0].text


@pytest.mark.anyio
@pytest.mark.parametrize(("content", "message"), [
    (None, "no database is configured"), ("{", "not valid JSON"), ({"mcp_write": True}, "environment of the MCP")])
async def test_the_server_starts_and_explains_what_is_missing(home, vault_env, content, message):
    if content is not None:
        write_settings(home, content)
    instructions, names, failed, answer = await ask_server(home, vault_env, "kp_search", {})
    assert "kp_search" in names and "kp_set" not in names
    assert failed and message in answer and message in instructions
    assert message in log_text(vault_env)


@pytest.mark.anyio
async def test_a_wrong_permission_grants_nothing_and_is_explained(home, vault_env):
    _, names, failed, answer = await ask_server(home, vault_env, "kp_search", {}, KPX_MCP_WRITE="yes",
                                                KPX_MCP_REVEAL="1")
    assert "kp_set" not in names and "kp_get_secret" not in names
    assert failed and "KPX_MCP_WRITE" in answer


@pytest.mark.anyio
async def test_the_server_reads_the_settings_file(home, vault_env, existing):
    write_settings(home, {"database": str(existing[0]), "keyfile": str(existing[1])})
    _, _, failed, answer = await ask_server(home, vault_env, "kp_search", {})
    assert not failed and json.loads(answer)["count"] == 0


def test_a_script_shares_the_settings(home, existing, vault_env):
    write_settings(home, {"database": str(existing[0]), "keyfile": str(existing[1])})
    environment = {name: value for name, value in os.environ.items() if not name.startswith("KPX_")}
    done = subprocess.run([sys.executable, "-m", "kpx_mcp.cli", "search"], check=False, capture_output=True,
                          env=environment | {"KPX_STATE_DIR": str(vault_env / "state")}, encoding="utf-8")
    assert done.returncode == 0 and json.loads(done.stdout)["count"] == 0
