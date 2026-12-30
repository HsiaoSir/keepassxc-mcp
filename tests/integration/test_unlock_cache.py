import json
import os
import subprocess
import sys
import threading
import time
import weakref
from concurrent.futures import ThreadPoolExecutor

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from pykeepass import PyKeePass
from support import SECRET, log_text

from kpx_mcp import mcp_server
from kpx_mcp.config import load_config
from kpx_mcp.editing.attachments import attachment_import
from kpx_mcp.editing.entries import add_entry
from kpx_mcp.entries import references
from kpx_mcp.errors import KpxError
from kpx_mcp.integrations.keychain import save_password
from kpx_mcp.log import configure
from kpx_mcp.lookup import reading
from kpx_mcp.lookup.doctor import doctor
from kpx_mcp.storage import vault as vault_module
from kpx_mcp.storage.credentials import logout


@pytest.fixture
def unlocked(monkeypatch):
    opened = []

    def unlock(*arguments, **keywords):
        kp = PyKeePass(*arguments, **keywords)
        opened.append(weakref.ref(kp))
        return kp

    monkeypatch.setattr(vault_module, "PyKeePass", unlock)
    return opened


@pytest.fixture
def cached(vault_env, monkeypatch, unlocked):
    add_entry("Work/a", username="alice", password=SECRET, url="https://a.example.com")
    monkeypatch.setenv("KPX_MCP_CACHE_SECONDS", "60")
    monkeypatch.setenv("KPX_MCP_REVEAL", "1")
    monkeypatch.setenv("KPX_MCP_WRITE", "1")
    unlocked.clear()
    return unlocked


def secret(ref="Work/a"):
    return mcp_server.kp_get_secret(ref)["value"]


def use_password_only(monkeypatch, password="master-password"):
    c = load_config()
    kp = PyKeePass(str(c.db), keyfile=str(c.keyfile))
    kp.password, kp.keyfile = password, None
    kp.save()
    monkeypatch.setenv("KPX_KEYFILE", "")


@pytest.mark.parametrize("setting", [None, "0"])
def test_every_call_unlocks_when_off(cached, monkeypatch, setting):
    monkeypatch.delenv("KPX_MCP_CACHE_SECONDS")
    if setting:
        monkeypatch.setenv("KPX_MCP_CACHE_SECONDS", setting)
    for _ in range(3):
        assert secret() == SECRET
    assert len(cached) == 3
    assert not [kp for kp in cached if kp()]


def test_reads_share_one_unlock(cached):
    assert secret() == SECRET
    assert mcp_server.kp_search("alice")["count"] == 1
    assert mcp_server.kp_host("a.example.com")["match"] == "exact"
    assert len(cached) == 1


def test_functions_outside_the_server_always_unlock(cached):
    secret()
    reading.get_secret("Work/a")
    assert len(cached) == 2


@pytest.mark.parametrize("value", ["-1", "1.5", "901", "", "on"])
def test_wrong_duration_is_an_error(cached, monkeypatch, value):
    monkeypatch.setenv("KPX_MCP_CACHE_SECONDS", value)
    with pytest.raises(KpxError, match="KPX_MCP_CACHE_SECONDS must be a whole number from 0 to 900"):
        load_config()


def test_duration_is_refused_in_the_settings_file(vault_env):
    file = vault_env / "home" / ".config" / "kpx" / "config.json"
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps({"mcp_cache_seconds": 60}))
    with pytest.raises(KpxError, match="environment of the MCP server"):
        load_config()


def test_change_with_the_same_size_and_time_is_seen(cached):
    c = load_config()
    assert secret() == SECRET
    before = c.db.stat()
    for number in range(500):
        kp = PyKeePass(str(c.db), keyfile=str(c.keyfile))
        value = f"{number:0{len(SECRET)}}"
        kp.find_entries(title="a", first=True).password = value
        kp.save()
        if c.db.stat().st_size == before.st_size:
            break
    os.utime(c.db, ns=(before.st_atime_ns, before.st_mtime_ns))
    after = c.db.stat()
    assert (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns)
    assert secret() == value


def test_own_write_is_read_back_and_forgets_the_database(cached):
    secret()
    mcp_server.kp_set("Work/a", password="new-value")
    assert not [kp for kp in cached if kp()]
    assert secret() == "new-value"


def test_failed_write_forgets_the_database_too(cached):
    secret()
    with pytest.raises(ToolError):
        mcp_server.kp_set("Work/missing", password="new-value")
    assert not cached[0]()
    assert secret() == SECRET


def test_write_never_starts_from_the_kept_database(cached):
    secret()
    kept = cached[0]()
    kept.find_entries(title="a", first=True).username = "changed in memory only"
    mcp_server.kp_set("Work/a", url="https://b.example.com")
    del kept
    assert mcp_server.kp_get_entry("Work/a")["username"] == "alice"


def test_database_is_forgotten_without_another_call(cached, monkeypatch):
    monkeypatch.setenv("KPX_MCP_CACHE_SECONDS", "1")
    secret()
    assert cached[0]()
    deadline = time.monotonic() + 10
    while cached[0]() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not cached[0]()


def test_failed_call_does_not_hold_the_database_after_its_time(cached):
    code = """
import gc, time, weakref
from kpx_mcp import mcp_server
from kpx_mcp.storage import vault
from mcp.server.mcpserver.exceptions import ToolError
gc.disable()
opened = []
original = vault.PyKeePass
def unlock(*arguments, **keywords):
    opened.append(weakref.ref(kp := original(*arguments, **keywords)))
    return kp
vault.PyKeePass = unlock
try:
    mcp_server.kp_get_entry("Work/missing")
except ToolError as error:
    cycle = [error]
    cycle.append(cycle)
    del cycle
time.sleep(2)
print(len(opened), [bool(kp()) for kp in opened])
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, timeout=50,
                            env=os.environ | {"KPX_MCP_CACHE_SECONDS": "1"})
    assert result.stdout.strip() == "1 [False]"


def test_use_does_not_extend_the_time(cached, monkeypatch):
    monkeypatch.setenv("KPX_MCP_CACHE_SECONDS", "1")
    started = time.monotonic()
    while time.monotonic() - started < 1.5:
        secret()
        time.sleep(0.05)
    assert len(cached) == 2


@pytest.mark.parametrize("hours", [8, -8])
def test_a_clock_that_jumped_ends_the_time(cached, monkeypatch, hours):
    secret()
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + hours * 3600)
    secret()
    assert len(cached) == 2


def test_removed_or_changed_key_file_is_noticed(cached):
    keyfile = load_config().keyfile
    content = keyfile.read_bytes()
    keyfile.chmod(0o600)
    secret()
    keyfile.unlink()
    with pytest.raises(ToolError, match="file not found"):
        secret()
    assert not [kp for kp in cached if kp()]
    keyfile.write_bytes(b"another key")
    with pytest.raises(ToolError, match="wrong master password or key file"):
        secret()
    keyfile.unlink()
    keyfile.write_bytes(content)
    assert secret() == SECRET


def test_logout_ends_access(cached, monkeypatch):
    use_password_only(monkeypatch)
    save_password(load_config().db, "master-password")
    assert secret() == secret() == SECRET
    assert len(cached) == 1
    logout()
    with pytest.raises(ToolError, match="no master password or key file"):
        secret()
    assert not [kp for kp in cached if kp()]


def test_changed_password_setting_is_noticed(cached, monkeypatch):
    use_password_only(monkeypatch)
    monkeypatch.setenv("KPX_PASSWORD", "master-password")
    assert secret() == secret() == SECRET
    assert len(cached) == 1
    monkeypatch.setenv("KPX_PASSWORD", "wrong")
    with pytest.raises(ToolError, match="wrong master password"):
        secret()


def test_another_database_is_noticed(cached, monkeypatch, tmp_path):
    secret()
    other = tmp_path / "other.kdbx"
    other.write_bytes(load_config().db.read_bytes())
    kp = PyKeePass(str(other), keyfile=str(load_config().keyfile))
    kp.find_entries(title="a", first=True).password = "of the other database"
    kp.save()
    monkeypatch.setenv("KPX_DB", str(other))
    assert secret() == "of the other database"


def test_missing_database_is_an_error(cached):
    secret()
    load_config().db.unlink()
    with pytest.raises(ToolError, match="no database at"):
        secret()
    assert not [kp for kp in cached if kp()]


def test_limits_apply_to_every_call(cached, monkeypatch):
    mcp_server.kp_add("Private/b", password=SECRET)
    assert secret("Private/b") == SECRET
    unlocks = len(cached)
    monkeypatch.setenv("KPX_MCP_GROUPS", "Work")
    with pytest.raises(ToolError, match="entry not found"):
        secret("Private/b")
    assert [e["path"] for e in mcp_server.kp_search()["entries"]] == ["Work/a"]
    monkeypatch.setenv("KPX_MCP_REVEAL", "0")
    with pytest.raises(ToolError, match="revealing values is off"):
        mcp_server.kp_get_entry("Work/a", reveal=True)
    assert len(cached) == unlocks


def test_every_secret_read_is_logged(cached, vault_env):
    configure(load_config())
    for _ in range(3):
        secret()
    lines = [json.loads(line) for line in log_text(vault_env).splitlines()]
    reads = [line for line in lines if line["op"] == "read_secret"]
    assert len(reads) == len({line["request_id"] for line in reads}) == 3
    assert SECRET not in log_text(vault_env)


def test_forgetting_is_logged_with_the_request_that_unlocked(cached, vault_env, monkeypatch):
    monkeypatch.setenv("KPX_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("KPX_MCP_CACHE_SECONDS", "1")
    configure(load_config())
    secret()
    deadline = time.monotonic() + 10
    while "vault_forgotten" not in log_text(vault_env) and time.monotonic() < deadline:
        time.sleep(0.05)
    lines = {line["op"]: line for line in map(json.loads, log_text(vault_env).splitlines())}
    assert lines["vault_forgotten"]["request_id"] == lines["vault_opened"]["request_id"]
    assert lines["vault_forgotten"]["reason"] == "expired"


def test_calls_that_arrive_together_unlock_once(cached):
    start = threading.Barrier(8)

    def call():
        start.wait()
        return secret()

    with ThreadPoolExecutor(8) as pool:
        assert [future.result() for future in [pool.submit(call) for _ in range(8)]] == [SECRET] * 8
    assert len(cached) == 1


def test_a_kept_database_is_used_by_one_thread_at_a_time(cached, monkeypatch):
    active, overlaps = [], []
    original = references.entry_path

    def entry_path(e):
        active.append(threading.get_ident())
        time.sleep(0.005)
        overlaps.extend(thread for thread in active if thread != threading.get_ident())
        active.remove(threading.get_ident())
        return original(e)

    monkeypatch.setattr(reading, "entry_path", entry_path)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda _: secret(), range(30)))
    assert not overlaps and len(cached) == 1


def test_reads_do_not_change_the_kept_database(cached, monkeypatch, tmp_path):
    source = tmp_path / "notes.txt"
    source.write_text(f"KEY={SECRET}\n")
    attachment_import("Work/a", str(source))
    mcp_server.kp_set("Work/a", otp="otpauth://totp/x?secret=JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP",
                      attributes={"HOSTS": "192.0.2.7"})
    mcp_server.kp_add("Work/deleted")
    mcp_server.kp_delete("Work/deleted")
    monkeypatch.setenv("KPX_MCP_FILES", "1")
    monkeypatch.setenv("KPX_MCP_FILE_DIRS", str(tmp_path))
    secret()
    unlocks = len(cached)
    kept = cached[-1]()
    before = vault_module._content(kept)
    mcp_server.kp_search()
    mcp_server.kp_groups()
    mcp_server.kp_get_entry("Work/a", reveal=True)
    mcp_server.kp_totp("Work/a")
    mcp_server.kp_host("192.0.2.7")
    mcp_server.kp_lint(hygiene=True)
    mcp_server.kp_locate([str(source)])
    mcp_server.kp_render_env(str(tmp_path / "out.txt"), template="kp://{Work/a}#password")
    mcp_server.kp_attachment_export("Work/a", str(tmp_path / "copy.txt"))
    with pytest.raises(ToolError, match="does not look like a private key|not supported on Windows"):
        mcp_server.kp_ssh_add("Work/a", attachment="notes.txt")
    assert len(cached) == unlocks
    assert vault_module._content(kept) == before


def test_parallel_reads_and_writes_return_current_values(cached):
    written = ["0"]
    mcp_server.kp_set("Work/a", password="0")
    seen = []

    def write():
        for number in range(1, 9):
            mcp_server.kp_set("Work/a", password=str(number))
            written.append(str(number))

    def read():
        while len(written) < 9:
            finished = int(written[-1])
            value = int(secret())
            seen.append((finished, value, int(written[-1]) + 1))

    with ThreadPoolExecutor(5) as pool:
        for future in [pool.submit(write), *[pool.submit(read) for _ in range(4)]]:
            future.result()
    assert not [versions for versions in seen if list(versions) != sorted(versions)]
    assert secret() == "8"


def test_kept_database_does_not_delay_the_end_of_the_process(cached):
    started = time.monotonic()
    code = "from kpx_mcp import mcp_server; print(mcp_server.kp_get_secret('Work/a')['value'])"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False, timeout=50,
                            env=os.environ | {"KPX_MCP_CACHE_SECONDS": "900"})
    assert result.stdout.strip() == SECRET and time.monotonic() - started < 50


def test_doctor_shows_the_duration_and_never_uses_a_kept_database(cached):
    secret()
    report = doctor()
    access = next(check["detail"] for check in report["checks"] if check["check"] == "mcp_access")
    assert "stays unlocked for 60 s" in access
    assert report["settings"]["mcp_cache_seconds"] == {"value": 60, "source": "KPX_MCP_CACHE_SECONDS"}
    assert len(cached) == 2
