import subprocess

import pytest
from support import SECRET, posix_only

from kpx_mcp import cli
from kpx_mcp.editing.entries import add_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.injection.render import render_env
from kpx_mcp.lookup.reading import get_secret

HOSTILE = ["$(touch pwned)", "`touch pwned`", "a;touch pwned", "a&touch pwned", "$HOME", "it's", "' ; touch pwned ; '",
           'say "hi"', "back\\slash\\", "a b#c", "!x", "~", "*", "line\ntouch pwned", "密碼", "\\'", "-n", "a\tb"]


def sourced(directory, shell):
    script = '. ./app.env; printf %s "$P"; printf %s "|$Q"'
    return subprocess.run([shell, "-c", script], cwd=directory, capture_output=True, text=True, check=True).stdout


@posix_only
@pytest.mark.parametrize("value", HOSTILE)
def test_shell_format_survives_every_value(vault_env, tmp_path, value):
    add_entry("A/e", password=value)
    render_env(str(tmp_path / "app.env"), template="P=kp://{A/e}\nexport Q=\"u:kp://{A/e}@host\"\n", format="shell")
    for shell in ("sh", "bash"):
        assert sourced(tmp_path, shell) == f"{value}|u:{value}@host"
    assert not (tmp_path / "pwned").exists()


@posix_only
def test_dotenv_format_is_also_safe_to_source(vault_env, tmp_path):
    value = "a b#c;touch pwned&\"!~*`touch pwned`密碼"
    add_entry("A/e", password=value)
    render_env(str(tmp_path / "app.env"), template="P=kp://{A/e}\nQ=1\n", format="dotenv")
    assert (tmp_path / "app.env").read_text(encoding="utf-8") == f"P='{value}'\nQ=1\n"
    assert sourced(tmp_path, "sh") == f"{value}|1" and not (tmp_path / "pwned").exists()


@pytest.mark.parametrize("value", ["it's", "back\\slash", "$HOME", "a${B}", "two\nlines", "a\tb"])
def test_values_dotenv_readers_disagree_on_are_refused(vault_env, tmp_path, value):
    add_entry("A/e", password=value)
    with pytest.raises(KpxError, match=r"line 2.*kpx run") as error:
        render_env(str(tmp_path / "app.env"), template="OK=1\nP=kp://{A/e}\n", format="dotenv")
    assert value not in str(error.value) and not (tmp_path / "app.env").exists()


@pytest.mark.parametrize("name", [".env", "app.env", ".env.local"])
def test_env_files_without_a_format_accept_only_harmless_values(vault_env, tmp_path, name):
    add_entry("A/safe", password=SECRET)
    add_entry("A/risky", password="a;touch pwned")
    render_env(str(tmp_path / name), template="P=kp://{A/safe}\n")
    with pytest.raises(KpxError, match=r"line 1.*format") as error:
        render_env(str(tmp_path / name), template="P=kp://{A/risky}\n", overwrite=True)
    assert "touch" not in str(error.value)
    assert (tmp_path / name).read_text(encoding="utf-8") == f"P={SECRET}\n"
    render_env(str(tmp_path / name), template="P=kp://{A/risky}\n", overwrite=True, format="raw")
    render_env(str(tmp_path / "config.yaml"), template="p: kp://{A/risky}\n")


@pytest.mark.parametrize("line", ["# kp://{A/e}", "echo kp://{A/e}", "P=kp://{A/e} # note", "P=$X-kp://{A/e}",
                                  "P='a'kp://{A/e}", "kp://{A/e}=x", "1P=kp://{A/e}"])
@pytest.mark.parametrize("format", ["shell", "dotenv"])
def test_references_outside_a_plain_assignment_are_refused(vault_env, tmp_path, line, format):
    add_entry("A/e", password=SECRET)
    with pytest.raises(KpxError, match="line 1"):
        render_env(str(tmp_path / "o"), template=f"{line}\n", format=format)
    assert not (tmp_path / "o").exists()


@posix_only
def test_generated_passwords_can_be_sourced(vault_env, tmp_path, capsys):
    template = tmp_path / "t"
    template.write_text("P=kp://{A/e}\r\nQ=1\n", encoding="utf-8", newline="")
    add_entry("A/e", generate=200)
    assert cli.main(["render", str(template), str(tmp_path / "app.env"), "--format", "shell"]) == 0
    assert sourced(tmp_path, "sh") == f"{get_secret('A/e')['value']}|1"
    template.write_text("P=kp://{A/e}\nQ=1\n", encoding="utf-8")
    assert cli.main(["render", str(template), str(tmp_path / "app.env"), "--format", "shell"]) == 0
    assert sourced(tmp_path, "sh") == f"{get_secret('A/e')['value']}|1"
