import datetime as dt
import os
import shutil
import stat
import time
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path

from kpx_mcp.config import Config, load_config
from kpx_mcp.errors import KpxError
from kpx_mcp.integrations.keychain import read_password
from kpx_mcp.log import daily_log_file
from kpx_mcp.settings_file import settings_path
from kpx_mcp.storage.settings import current_settings
from kpx_mcp.storage.vault import vault

SLOW_OPEN_SECONDS = 10


def doctor() -> dict:
    c = load_config()
    checks: list[tuple[str, Callable[[], str]]] = [
        ("settings", _settings_file),
        ("database", lambda: _private_file(c.db)),
        ("keyfile", lambda: _private_file(c.keyfile) if c.keyfile else "not used"),
        ("password", lambda: _password_source(c)),
        ("vault", lambda: _opens(c)),
        ("backups", lambda: _latest_backup(c)),
        ("log", lambda: _private_file(daily_log_file(c.log_file, dt.date.today()))),
        ("ssh_agent", _ssh_agent),
        ("mcp_access", lambda: _mcp_access(c)),
    ]
    results = [_run(name, check) for name, check in checks]
    return {"ok": all(r["ok"] for r in results), "checks": results, "settings": _settings(c),
            "versions": {name: version(name) for name in ("kpx-mcp", "mcp", "pykeepass")}}


def _run(name: str, check: Callable[[], str]) -> dict:
    try:
        return {"check": name, "ok": True, "detail": check()}
    except KpxError as error:
        return {"check": name, "ok": False, "detail": str(error)}


def _settings_file() -> str:
    path = settings_path()
    if not path.is_file():
        return f"{path} does not exist"
    if os.name != "nt" and (mode := stat.S_IMODE(path.stat().st_mode)) & 0o022:
        raise KpxError(f"{path} can be changed by others (mode {mode:o}); run chmod go-w")
    return str(path)


def _settings(c: Config) -> dict[str, dict]:
    values: dict[str, dict] = current_settings()["settings"]
    environment = {"password": ("KPX_PASSWORD", "set" if c.password else None),
                   "lock_timeout": ("KPX_LOCK_TIMEOUT", c.lock_timeout_seconds),
                   "log": ("KPX_LOG" if "KPX_LOG" in os.environ else "KPX_STATE_DIR", str(c.log_file)),
                   "log_level": ("KPX_LOG_LEVEL", c.log_level),
                   "log_retention_days": ("KPX_LOG_RETENTION_DAYS", c.log_retention_days),
                   "mcp_write": ("KPX_MCP_WRITE", c.mcp_write), "mcp_reveal": ("KPX_MCP_REVEAL", c.mcp_reveal),
                   "mcp_groups": ("KPX_MCP_GROUPS", list(c.mcp_groups)),
                   "mcp_files": ("KPX_MCP_FILES", c.mcp_files),
                   "mcp_file_dirs": ("KPX_MCP_FILE_DIRS", [str(d) for d in c.mcp_file_dirs]),
                   "mcp_cache_seconds": ("KPX_MCP_CACHE_SECONDS", c.mcp_cache_seconds)}
    return values | {name: {"value": value, "source": variable if variable in os.environ else "default"}
                     for name, (variable, value) in environment.items()}


def _private_file(path: Path) -> str:
    if not path.is_file():
        raise KpxError(f"{path} is missing")
    if os.name == "nt":
        return str(path)
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        raise KpxError(f"{path} is readable by others (mode {mode:o}); run chmod go-rwx")
    return f"{path} (mode {mode:o})"


def _opens(c: Config) -> str:
    if not c.database or not c.db.is_file():
        raise KpxError("skipped, no database")
    started = time.perf_counter()
    with vault(c=c) as kp:
        major, minor = kp.version
        entries = len(kp.entries)
    seconds = time.perf_counter() - started
    if major < 4:
        raise KpxError(f"KDBX {major}.{minor} is read-only here; save it as KDBX 4 in KeePassXC")
    if seconds > SLOW_OPEN_SECONDS:
        raise KpxError(f"opening took {seconds:.1f} s; lower the key derivation cost in KeePassXC")
    return f"KDBX {major}.{minor}, {entries} entries, opened in {seconds:.1f} s"


def _latest_backup(c: Config) -> str:
    if not c.database:
        raise KpxError("skipped, no database")
    backups = sorted(c.backup_dir.glob(f"{c.db.stem}-*.kdbx"), key=lambda path: path.stat().st_mtime)
    return f"{len(backups)} backups, latest {backups[-1].name}" if backups else "none yet"


def _password_source(c: Config) -> str:
    if c.password:
        return "from KPX_PASSWORD"
    if not c.database:
        raise KpxError("skipped, no database")
    return "in the system keychain" if read_password(c.db) else "not set"


def _ssh_agent() -> str:
    if os.name == "nt":
        return "not supported on Windows"
    if not shutil.which("ssh-add"):
        return "ssh-add is not installed; SSH keys cannot be loaded"
    if not os.environ.get("SSH_AUTH_SOCK"):
        return "SSH_AUTH_SOCK is not set; SSH keys cannot be loaded"
    return "available"


def _mcp_access(c: Config) -> str:
    return (f"{'read and write' if c.mcp_write else 'read-only'}, "
            f"values {'visible' if c.mcp_reveal else 'hidden'}, "
            f"groups: {', '.join(c.mcp_groups) or 'all'}"
            + (f", files in: {', '.join(str(d) for d in c.mcp_file_dirs)}" if c.mcp_files else "")
            + (f", stays unlocked for {c.mcp_cache_seconds} s" if c.mcp_cache_seconds else ""))
