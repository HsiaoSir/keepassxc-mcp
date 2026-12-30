import os
import shutil
import stat
import time
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path

from kpx_mcp.config import Config, load_config
from kpx_mcp.errors import KpxError
from kpx_mcp.storage.vault import vault

SLOW_OPEN_SECONDS = 10


def doctor() -> dict:
    c = load_config()
    checks: list[tuple[str, Callable[[], str]]] = [
        ("database", lambda: _private_file(c.db)),
        ("keyfile", lambda: _private_file(c.keyfile) if c.keyfile else "not used"),
        ("vault", lambda: _opens(c)),
        ("backups", lambda: _latest_backup(c)),
        ("log", lambda: _private_file(c.log_file)),
        ("ssh_agent", _ssh_agent),
    ]
    results = [_run(name, check) for name, check in checks]
    return {"ok": all(r["ok"] for r in results), "checks": results,
            "versions": {name: version(name) for name in ("kpx-mcp", "mcp", "pykeepass")}}


def _run(name: str, check: Callable[[], str]) -> dict:
    try:
        return {"check": name, "ok": True, "detail": check()}
    except KpxError as error:
        return {"check": name, "ok": False, "detail": str(error)}


def _private_file(path: Path) -> str:
    if not path.is_file():
        raise KpxError(f"{path} is missing")
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        raise KpxError(f"{path} is readable by others (mode {mode:o}); run chmod go-rwx")
    return f"{path} (mode {mode:o})"


def _opens(c: Config) -> str:
    if not c.db.is_file():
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
    backups = sorted(c.backup_dir.glob(f"{c.db.stem}-*.kdbx"), key=lambda path: path.stat().st_mtime)
    return f"{len(backups)} backups, latest {backups[-1].name}" if backups else "none yet"


def _ssh_agent() -> str:
    if not shutil.which("ssh-add"):
        raise KpxError("ssh-add is not installed")
    if not os.environ.get("SSH_AUTH_SOCK"):
        raise KpxError("SSH_AUTH_SOCK is not set")
    return "available"
