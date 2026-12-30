import io
import json
import subprocess
import sys

import pytest
from mcp import Client
from support import SECRET, log_text, posix_only

from kpx_mcp import cli
from kpx_mcp.config import load_config
from kpx_mcp.editing.entries import add_entry, set_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.importing.spec import import_spec
from kpx_mcp.injection.render import render_env
from kpx_mcp.injection.run import run_with_secrets
from kpx_mcp.integrations.ssh_agent.agent import load_private_key
from kpx_mcp.lookup.reading import get_entry, get_secret, totp
from kpx_mcp.lookup.search import search
from kpx_mcp.mcp_server import create_server
from kpx_mcp.storage.vault import vault

HIDDEN = "********"
OTHER = "0ther-F4ke-Secret"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def protected_key(vault_env):
    add_entry("A/api", password="p" * 10, attributes={"API_KEY": "old"}, protected=["API_KEY"])
    return vault_env


def shown_key():
    assert search(SECRET)["total"] == 0 or get_entry("A/api")["attributes"]["API_KEY"] == SECRET
    return get_entry("A/api")["attributes"]["API_KEY"]


def write_spec(tmp_path, **entry):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps({"entries": [{"path": "A/api", **entry}]}), encoding="utf-8")
    return str(path)


def test_changing_a_value_keeps_its_protection(protected_key, capsys):
    assert "warnings" not in set_entry("A/api", attributes={"API_KEY": SECRET})["updated"][0]
    assert shown_key() == HIDDEN
    assert cli.main(["set", "A/api", "--attr", f"API_KEY={OTHER}"]) == 0
    assert shown_key() == HIDDEN and get_secret("kp://A/api#API_KEY")["value"] == OTHER


@pytest.mark.anyio
async def test_changing_a_value_over_mcp_keeps_its_protection(protected_key, monkeypatch):
    monkeypatch.setenv("KPX_MCP_WRITE", "1")
    async with Client(create_server(load_config())) as client:
        await client.call_tool("kp_set", {"refs": ["A/api"], "attributes": {"API_KEY": SECRET}})
        assert shown_key() == HIDDEN
        await client.call_tool("kp_set", {"refs": ["A/api"], "unprotected": ["API_KEY"]})
        assert shown_key() == SECRET


def test_importing_a_value_keeps_its_protection(protected_key, tmp_path):
    result = import_spec(write_spec(tmp_path, attributes={"API_KEY": SECRET}))
    assert result["counts"] == {"updated": 1} and shown_key() == HIDDEN
    assert import_spec(write_spec(tmp_path, attributes={"API_KEY": SECRET}))["counts"] == {"unchanged": 1}
    import_spec(write_spec(tmp_path, attributes={"API_KEY": SECRET}, unprotected=["API_KEY"]))
    assert shown_key() == SECRET


def test_protection_is_removed_and_added_only_on_request(protected_key, capsys):
    assert cli.main(["set", "A/api", "--unprotect", "API_KEY"]) == 0
    assert shown_key() == "old"
    assert cli.main(["set", "A/api", "--protect", "API_KEY"]) == 0
    assert shown_key() == HIDDEN
    with pytest.raises(KpxError, match="both"):
        set_entry("A/api", protected=["API_KEY"], unprotected=["API_KEY"])
    with pytest.raises(KpxError, match="no attribute 'API_KEI'"):
        set_entry("A/api", protected=["API_KEI"])


def test_unprotected_secret_names_are_reported_without_the_value(vault_env, tmp_path):
    names = {"API_KEY": SECRET, "Client Secret": SECRET, "region": "eu"}
    added = add_entry("A/api", password="p" * 10, attributes=names)
    changed = set_entry("A/api", attributes={"token": SECRET})["updated"][0]
    imported = import_spec(write_spec(tmp_path, attributes={"db_password": SECRET}))["entries"][0]
    assert ["API_KEY" in w or "Client Secret" in w for w in added["warnings"]] == [True, True]
    assert "token" in changed["warnings"][0] and "db_password" in imported["warnings"][0]
    assert SECRET not in json.dumps([added["warnings"], changed, imported]) + log_text(vault_env)
    assert "warnings" not in add_entry("A/safe", attributes={"API_KEY": SECRET}, protected=["API_KEY"])


def test_run_hides_the_master_password_from_the_command(vault_env, tmp_path, monkeypatch):
    add_entry("A/db", password=SECRET)
    out = tmp_path / "env.json"
    script = "import json,os,sys;json.dump(dict(os.environ),open(sys.argv[1],'w'))"
    config = load_config()
    monkeypatch.setattr("kpx_mcp.injection.run.vault", lambda: vault(c=config))
    monkeypatch.setenv("KPX_PASSWORD", OTHER)
    assert run_with_secrets([sys.executable, "-c", script, str(out)], env={"DB": "kp://A/db"}) == 0
    child = json.loads(out.read_text(encoding="utf-8"))
    assert child["DB"] == SECRET and "KPX_PASSWORD" not in child and OTHER not in out.read_text(encoding="utf-8")


@posix_only
def test_ssh_add_does_not_receive_the_master_password(vault_env, monkeypatch):
    seen = {}

    def record(command, **options):
        seen.update(options["env"])
        return subprocess.CompletedProcess(command, 0, b"", b"added")

    monkeypatch.setenv("KPX_PASSWORD", OTHER)
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/none")
    monkeypatch.setattr(subprocess, "run", record)
    load_private_key(b"key", "phrase", 60, False)
    assert seen["KPX_SSH_PASSPHRASE"] == "phrase" and "KPX_PASSWORD" not in seen


@pytest.mark.parametrize("arguments", [
    ["--env", f"TOKEN={SECRET}"], ["--env", SECRET], ["--env", f"{SECRET}=kp://A/x"], ["--env", f"T=uuid:{SECRET}"],
    ["--env", f"T=A/{SECRET}"], ["--askpass", SECRET], ["--askpass", f"uuid:{SECRET}"],
    ["--env", f"T=kp://{{A/x}}{SECRET}"], ["--env", f"T=kp://{{{SECRET}"]])
def test_plain_text_instead_of_a_reference_is_never_repeated(vault_env, capfd, arguments):
    add_entry("A/x", password="p" * 10)
    assert cli.main(["run", *arguments, "--", sys.executable, "-c", "print('ran')"]) == 1
    out, err = capfd.readouterr()
    assert "ran" not in out and "error" in json.loads(err)
    assert SECRET not in out + err + log_text(vault_env)


def test_run_accepts_an_identifier(vault_env, tmp_path):
    identifier = add_entry("A/x", password=SECRET, attributes={"API Key": OTHER})["uuid"]
    out = tmp_path / "out"
    script = "import os,sys;open(sys.argv[1],'w').write(os.environ['P']+os.environ['K'])"
    assert run_with_secrets([sys.executable, "-c", script, str(out)],
                            env={"P": f"uuid:{identifier}", "K": f"uuid:{identifier}#{{API Key}}"}) == 0
    assert out.read_text(encoding="utf-8") == SECRET + OTHER


def test_revealing_an_entry_is_logged_with_names_only(vault_env, capsys):
    uri = "otpauth://totp/x?secret=JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
    add_entry("A/r", password=SECRET, attributes={"KEY": OTHER, "open": "eu"}, protected=["KEY"], otp=uri)
    before = log_text(vault_env)
    get_entry("A/r")
    assert "read_secret" not in log_text(vault_env)[len(before):]
    assert cli.main(["get", "A/r", "--reveal"]) == 0
    logged = [json.loads(line) for line in log_text(vault_env)[len(before):].splitlines()]
    [read] = [line for line in logged if line["op"] == "read_secret"]
    assert read["target"] == "A/r" and read["fields"] == ["password", "KEY", "otp"]
    assert not any(value in log_text(vault_env) for value in (SECRET, OTHER, "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"))


def test_rendering_logs_entry_and_field(vault_env, tmp_path):
    ref = add_entry("A/r", password=SECRET, attributes={"KEY": OTHER})["ref"]
    render_env(str(tmp_path / "o"), template=f"A={ref}\nB={ref}#KEY\n")
    assert '"A/r#password", "A/r#KEY"' in log_text(vault_env) and SECRET not in log_text(vault_env)


def test_secrets_from_stdin(vault_env, monkeypatch, capsys):
    seed = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{SECRET}\n{seed}\n{OTHER}\nsecond\n"))
    assert cli.main(["add", "A/s", "--password", "-", "--otp", "-", "--secret-attr", "API Key",
                     "--secret-attr", "B"]) == 0
    assert get_secret("A/s")["value"] == SECRET and len(totp("A/s")["code"]) == 6
    assert get_secret("kp://A/s#{API Key}")["value"] == OTHER and get_secret("kp://A/s#B")["value"] == "second"
    assert get_entry("A/s")["attributes"] == {"API Key": HIDDEN, "B": HIDDEN}
    monkeypatch.setattr("sys.stdin", io.StringIO("line 1\nline 2\n"))
    assert cli.main(["set", "A/s", "--secret-attr", "B"]) == 0
    assert get_secret("kp://A/s#B")["value"] == "line 1\nline 2"
    out, err = capsys.readouterr()
    assert not any(value in out + err + log_text(vault_env) for value in (SECRET, OTHER, seed, "line 1"))


@pytest.mark.parametrize("given", ["", "only-one\n"])
def test_missing_lines_on_stdin_change_nothing(vault_env, monkeypatch, capsys, given):
    monkeypatch.setattr("sys.stdin", io.StringIO(given))
    assert cli.main(["add", "A/s", "--otp", "-", "--secret-attr", "B"]) == 1
    assert "only-one" not in capsys.readouterr().err and search()["total"] == 0


def test_secrets_are_asked_for_in_a_terminal(vault_env, monkeypatch, capsys):
    class Terminal(io.StringIO):
        def isatty(self):
            return True

    prompts = []
    monkeypatch.setattr("sys.stdin", Terminal())
    monkeypatch.setattr("getpass.getpass", lambda prompt: prompts.append(prompt) or SECRET)
    assert cli.main(["add", "A/s", "--secret-attr", "B"]) == 0
    assert len(prompts) == 1 and "B" in prompts[0] and get_secret("kp://A/s#B")["value"] == SECRET
