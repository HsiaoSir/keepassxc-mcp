import pytest
from support import is_private, posix_only

from kpx_mcp.editing.entries import add_entry, delete
from kpx_mcp.errors import KpxError
from kpx_mcp.lookup.search import search
from kpx_mcp.storage.vault import init_vault


def test_init_files_and_modes(vault_env, monkeypatch):
    monkeypatch.setenv("KPX_DB", str(vault_env / "new" / "test.kdbx"))
    monkeypatch.setenv("KPX_KEYFILE", str(vault_env / "new-key" / "test.key"))
    assert len(init_vault()["created"]) == 2
    assert is_private(vault_env / "new" / "test.kdbx")
    assert is_private(vault_env / "new-key" / "test.key")
    assert init_vault()["created"] == []


def test_wrong_path_is_an_error_and_creates_nothing(vault_env, monkeypatch):
    missing = vault_env / "typo" / "test.kdbx"
    monkeypatch.setenv("KPX_DB", str(missing))
    for attempt in (search, lambda: add_entry("A/b"), lambda: delete("A/b")):
        with pytest.raises(KpxError, match="no database at"):
            attempt()
    assert not missing.parent.exists()


@posix_only
def test_existing_directories_keep_their_mode(vault_env, monkeypatch):
    shared = vault_env / "documents"
    shared.mkdir()
    shared.chmod(0o755)
    monkeypatch.setenv("KPX_DB", str(shared / "own.kdbx"))
    monkeypatch.setenv("KPX_KEYFILE", str(shared / "own.key"))
    monkeypatch.setenv("KPX_BACKUP_DIR", str(shared))
    init_vault()
    add_entry("A/b", password="p" * 10)
    delete("A/b")
    assert shared.stat().st_mode & 0o777 == 0o755
