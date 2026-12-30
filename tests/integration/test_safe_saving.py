import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest
from pykeepass import PyKeePass
from support import posix_only

from kpx_mcp.editing.entries import add_entry, delete, set_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.importing.spec import import_spec
from kpx_mcp.lookup.search import search
from kpx_mcp.storage import vault as vault_module
from kpx_mcp.storage.vault import init_vault, vault

HANG_BEFORE_REPLACE = """
import os, sys, time
from kpx_mcp.editing.entries import add_entry
def hang(source, target):
    print("ready", flush=True)
    time.sleep(120)
os.replace = hang
import shutil
shutil.move = hang
add_entry("K/killed", password="p" * 10)
"""


@pytest.fixture
def database(vault_env):
    add_entry("A/base", password="p" * 10)
    return vault_env / "v" / "test.kdbx"


@pytest.fixture
def newer_version(database):
    before = database.read_bytes()
    add_entry("A/from-keepassxc", password="p" * 10)
    newer = database.read_bytes()
    database.write_bytes(before)
    return newer


def titles():
    return {entry["title"] for entry in search()["entries"]}


def names(directory: Path) -> set[str]:
    return {path.name for path in directory.glob("*")}


def test_change_while_unlocking_is_not_overwritten(database, newer_version, monkeypatch):
    unlock = vault_module._unlock

    def unlock_slowly(*args):
        kp = unlock(*args)
        database.write_bytes(newer_version)
        return kp

    monkeypatch.setattr(vault_module, "_unlock", unlock_slowly)
    with pytest.raises(KpxError, match="changed on disk"):
        add_entry("A/mine", password="p" * 10)
    assert database.read_bytes() == newer_version


def test_change_with_the_same_time_stamp_is_not_overwritten(database, newer_version):
    status = database.stat()
    with pytest.raises(KpxError, match="changed on disk"), vault(write=True):
        database.write_bytes(newer_version)
        os.utime(database, ns=(status.st_atime_ns, status.st_mtime_ns))
    assert database.read_bytes() == newer_version


def test_change_while_saving_is_not_overwritten(database, newer_version, monkeypatch):
    save = PyKeePass.save

    def save_slowly(self, *args, **options):
        save(self, *args, **options)
        database.write_bytes(newer_version)

    monkeypatch.setattr(PyKeePass, "save", save_slowly)
    with pytest.raises(KpxError, match="changed on disk"):
        add_entry("A/mine", password="p" * 10)
    assert database.read_bytes() == newer_version


def test_removed_database_is_not_recreated(database):
    with pytest.raises(KpxError, match="changed on disk"), vault(write=True):
        database.unlink()
    assert not database.exists()


def test_damaged_output_never_replaces_the_database(database, monkeypatch):
    before, files = database.read_bytes(), names(database.parent)
    save = PyKeePass.save

    def save_damaged(self, target=None, **options):
        save(self, target, **options)
        if target is not None:
            target.seek(-40, os.SEEK_END)
            target.truncate()

    monkeypatch.setattr(PyKeePass, "save", save_damaged)
    with pytest.raises(KpxError, match="verification"):
        add_entry("A/mine", password="p" * 10)
    assert database.read_bytes() == before and names(database.parent) == files


def test_failed_replacement_leaves_no_files(database, monkeypatch):
    before, files = database.read_bytes(), names(database.parent)
    kept = names(database.parent / "backups" / "previous")

    def fail(*_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("kpx_mcp.storage.saving._replace", fail)
    with pytest.raises(OSError, match="No space"):
        add_entry("A/mine", password="p" * 10)
    assert database.read_bytes() == before and names(database.parent) == files
    assert names(database.parent / "backups" / "previous") == kept


def test_a_neighbouring_tmp_file_is_left_alone(database, vault_env, monkeypatch):
    own = database.with_suffix(".tmp")
    own.write_text("mine", encoding="utf-8")
    add_entry("A/more", password="p" * 10)
    assert own.read_text(encoding="utf-8") == "mine"
    new = vault_env / "v" / "new.kdbx"
    new.with_suffix(".tmp").write_text("mine", encoding="utf-8")
    monkeypatch.setenv("KPX_DB", str(new))
    init_vault()
    assert new.with_suffix(".tmp").read_text(encoding="utf-8") == "mine"


@posix_only
def test_symbolic_link_stays_and_its_target_is_updated(database, vault_env, monkeypatch):
    link = vault_env / "link.kdbx"
    link.symlink_to(database)
    before = database.read_bytes()
    monkeypatch.setenv("KPX_DB", str(link))
    add_entry("A/through-link", password="p" * 10)
    assert link.is_symlink() and database.read_bytes() != before
    monkeypatch.setenv("KPX_DB", str(database))
    assert titles() == {"base", "through-link"}


@posix_only
@pytest.mark.parametrize("mode", [0o600, 0o640])
def test_permissions_are_kept(database, mode):
    database.chmod(mode)
    add_entry("A/more", password="p" * 10)
    assert stat.S_IMODE(database.stat().st_mode) == mode


def test_every_write_keeps_the_version_before_it(database):
    before = database.read_bytes()
    add_entry("A/next", password="p" * 10)
    newest = max((database.parent / "backups" / "previous").iterdir())
    assert newest.read_bytes() == before


def test_previous_versions_are_limited_and_other_backups_are_kept(database):
    backups = database.parent / "backups"
    delete("A/base")
    foreign = [backups / "test-20200101-000000-000000-delete.kdbx", backups / "previous" / "other-20200101.kdbx",
               backups / "previous" / "test-notes.txt"]
    for path in foreign:
        path.write_text("keep", encoding="utf-8")
    kept = names(backups)
    for number in range(12):
        add_entry(f"A/{number}", password="p" * 10)
    assert names(backups) == kept and all(path.exists() for path in foreign)
    assert len(names(backups / "previous")) == 10 + 2


def test_killed_writer_leaves_a_usable_database(database):
    before, files = database.read_bytes(), names(database.parent)
    writer = subprocess.Popen([sys.executable, "-c", HANG_BEFORE_REPLACE], stdout=subprocess.PIPE, text=True)
    try:
        assert writer.stdout.readline().strip() == "ready"
    finally:
        writer.kill()
        writer.communicate()
    assert database.read_bytes() == before
    add_entry("A/after", password="p" * 10)
    assert titles() == {"base", "after"} and names(database.parent) == files


def test_failed_operations_leave_no_backup(database, tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"entries": [
        {"path": "A/new", "password": {"ref": "Shared/missing"}}]}), encoding="utf-8")
    backups = database.parent / "backups"
    before = names(backups)
    for attempt in (lambda: delete("A/missing"), lambda: delete("Missing", group=True),
                    lambda: set_entry(["A/base", "A/missing"], url="x"), lambda: import_spec(str(spec))):
        with pytest.raises(KpxError, match="not found"):
            attempt()
    assert names(backups) == before
