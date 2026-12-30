import os
import shutil
import subprocess

import pytest
from support import SECRET

from kpx_mcp.editing.attachments import attachment_import
from kpx_mcp.editing.entries import add_entry, set_entry
from kpx_mcp.lookup.reading import get_entry, get_secret
from kpx_mcp.lookup.search import search
from kpx_mcp.storage.vault import init_vault

pytestmark = pytest.mark.skipif(not shutil.which("keepassxc-cli"), reason="keepassxc-cli not installed")


def keepassxc(command, *arguments, unlock=("--no-password", "-k"), stdin=""):
    key = [*unlock, os.environ["KPX_KEYFILE"]] if unlock else []
    done = subprocess.run(["keepassxc-cli", command, "-q", *key, os.environ["KPX_DB"], *arguments],
                          check=False, capture_output=True, encoding="utf-8", input=stdin)
    assert done.returncode == 0, done.stderr
    return done.stdout


def shown(entry, attribute):
    return keepassxc("show", entry, "-s", "-a", attribute).rstrip("\r\n")


def test_keepassxc_reads_our_writes(vault_env, tmp_path):
    file = tmp_path / "key.bin"
    file.write_bytes(bytes(range(256)))
    add_entry("Interop/one", username="u", password=SECRET, url="https://a.example", notes="n1\nn2",
              attributes={"API_KEY": SECRET + "2", 'say "hi"': "\u5bc6\u78bc"}, protected=["API_KEY"])
    attachment_import("Interop/one", str(file))
    set_entry("Interop/one", username="changed")
    assert shown("Interop/one", "UserName") == "changed"
    assert shown("Interop/one", "Password") == SECRET
    assert shown("Interop/one", "API_KEY") == SECRET + "2"
    assert shown("Interop/one", 'say "hi"') == "\u5bc6\u78bc"
    assert shown("Interop/one", "Notes").splitlines() == ["n1", "n2"]
    keepassxc("attachment-export", "Interop/one", "key.bin", str(tmp_path / "out"))
    assert (tmp_path / "out").read_bytes() == file.read_bytes()


def test_keepassxc_resolves_our_references(vault_env):
    shared = add_entry("Shared/root", username="root", password=SECRET)
    add_entry("Interop/login", password="{REF:P@I:" + shared["uuid"].upper() + "}")
    assert shown("Interop/login", "Password") == SECRET


def test_we_read_and_change_what_keepassxc_wrote(vault_env, tmp_path):
    add_entry("Interop/one", username="u", password=SECRET, attributes={"K": "v"}, protected=["K"])
    keepassxc("add", "-u", "them", "--url", "https://b.example", "-p", "Interop/two", stdin=f"{SECRET}3\n")
    keepassxc("edit", "-u", "edited", "Interop/one")
    file = tmp_path / "f.txt"
    file.write_bytes(b"data")
    keepassxc("attachment-import", "Interop/two", "f.txt", str(file))
    assert search("b.example")["entries"][0]["username"] == "them"
    assert get_secret("Interop/two")["value"] == SECRET + "3"
    assert get_entry("Interop/two")["attachments"] == [{"name": "f.txt", "size": 4}]
    assert get_entry("Interop/one")["username"] == "edited" and get_secret("Interop/one", "K")["value"] == "v"
    set_entry("Interop/two", username="ours")
    assert shown("Interop/two", "UserName") == "ours" and shown("Interop/one", "K") == "v"


def test_keepassxc_opens_our_password_database(vault_env, monkeypatch):
    monkeypatch.setenv("KPX_DB", str(vault_env / "password" / "own.kdbx"))
    monkeypatch.setenv("KPX_KEYFILE", "")
    monkeypatch.setenv("KPX_PASSWORD", SECRET)
    init_vault()
    add_entry("Interop/one", username="u", password="p" * 10)
    assert "one" in keepassxc("ls", "Interop", unlock=(), stdin=f"{SECRET}\n")
