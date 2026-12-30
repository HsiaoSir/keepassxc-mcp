import io
import json

import keyring
import pytest
from keyring.backends.fail import Keyring as NoKeychain
from support import SECRET, log_text

from kpx_mcp import cli
from kpx_mcp.editing.entries import add_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.lookup.search import search
from kpx_mcp.storage.credentials import login
from kpx_mcp.storage.vault import init_vault


@pytest.fixture
def password_vault(vault_env, monkeypatch):
    monkeypatch.setenv("KPX_DB", str(vault_env / "password" / "own.kdbx"))
    monkeypatch.setenv("KPX_KEYFILE", "")
    init_vault(password=SECRET)
    return vault_env


def test_password_vault_opens_after_login(password_vault, monkeypatch, capsys):
    with pytest.raises(KpxError, match="kpx login"):
        search()
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{SECRET}\n"))
    assert cli.main(["login", "--stdin"]) == 0
    add_entry("A/b", password="p" * 10)
    assert search()["count"] == 1
    assert cli.main(["logout"]) == 0
    with pytest.raises(KpxError, match="kpx login"):
        search()
    assert SECRET not in capsys.readouterr().out + log_text(password_vault)


def test_wrong_password_is_not_saved(password_vault, keychain):
    with pytest.raises(KpxError, match="wrong master password"):
        login("nope")
    assert keychain.passwords == {}


def test_password_and_key_file_together(vault_env, monkeypatch):
    monkeypatch.setenv("KPX_DB", str(vault_env / "both" / "own.kdbx"))
    init_vault(password=SECRET)
    with pytest.raises(KpxError, match="wrong master password or key file"):
        search()
    login(SECRET)
    assert search()["count"] == 0


def test_key_file_vault_never_asks_the_keychain(vault_env, monkeypatch):
    monkeypatch.setattr("kpx_mcp.storage.vault.read_password", lambda db: pytest.fail("keychain was used"))
    assert search()["count"] == 0


def test_init_with_password_unlocks_right_away(vault_env, monkeypatch, capsys):
    monkeypatch.setenv("KPX_DB", str(vault_env / "fresh" / "own.kdbx"))
    monkeypatch.setenv("KPX_KEYFILE", "")
    monkeypatch.setattr("getpass.getpass", lambda prompt: SECRET)
    assert cli.main(["init", "--password"]) == 0
    assert json.loads(capsys.readouterr().out)["keyfile"] is None
    assert search()["count"] == 0


def test_without_a_keychain_the_message_names_the_alternative(password_vault):
    keyring.set_keyring(NoKeychain())
    with pytest.raises(KpxError, match="kpx login or set KPX_KEYFILE"):
        search()
    with pytest.raises(KpxError, match="KPX_PASSWORD"):
        login(SECRET)
