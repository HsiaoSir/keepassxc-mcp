import os
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from kpx_mcp.errors import KpxError

LOG_LEVELS = ("DEBUG", "INFO", "WARN", "ERROR")
SWITCH = {"1": True, "true": True, "0": False, "false": False}


@dataclass
class Config:
    db: Path
    keyfile: Path | None
    new_keyfile: Path | None
    password: str | None
    backup_dir: Path
    lock_timeout_seconds: int
    log_file: Path
    log_level: str
    log_retention_days: int
    mcp_write: bool
    mcp_reveal: bool
    mcp_groups: tuple[str, ...]
    mcp_files: bool
    mcp_file_dirs: tuple[Path, ...]

    @classmethod
    def from_env(cls) -> Self:
        home = Path.home()
        db = Path(os.environ.get("KPX_DB", home / "Vaults" / "ai.kdbx")).expanduser()
        chosen = os.environ.get("KPX_KEYFILE")
        default = home / ".config" / "kpx" / "ai.key"
        new_keyfile = default if chosen is None else Path(chosen).expanduser() if chosen else None
        state = Path(os.environ.get("KPX_STATE_DIR", home / ".local" / "state" / "kpx")).expanduser()
        return cls(
            db=db,
            keyfile=new_keyfile if chosen or (new_keyfile and new_keyfile.exists()) else None,
            new_keyfile=new_keyfile,
            password=os.environ.get("KPX_PASSWORD") or None,
            backup_dir=Path(os.environ.get("KPX_BACKUP_DIR", db.parent / "backups")).expanduser(),
            lock_timeout_seconds=_positive_int("KPX_LOCK_TIMEOUT", "60"),
            log_file=Path(os.environ.get("KPX_LOG", state / "operations.log")).expanduser(),
            log_level=_log_level(os.environ.get("KPX_LOG_LEVEL", "INFO")),
            log_retention_days=_positive_int("KPX_LOG_RETENTION_DAYS", "365"),
            mcp_write=_switch("KPX_MCP_WRITE"),
            mcp_reveal=_switch("KPX_MCP_REVEAL"),
            mcp_groups=_group_paths("KPX_MCP_GROUPS"),
            mcp_files=(files := _switch("KPX_MCP_FILES")),
            mcp_file_dirs=_directories("KPX_MCP_FILE_DIRS") if files else (),
        )


def _log_level(value: str) -> str:
    level = value.upper()
    if level not in LOG_LEVELS:
        raise KpxError(f"KPX_LOG_LEVEL must be one of {', '.join(LOG_LEVELS)}")
    return level


def _positive_int(name: str, default: str) -> int:
    value = os.environ.get(name, default)
    if not value.isdecimal() or int(value) < 1:
        raise KpxError(f"{name} must be a positive integer")
    return int(value)


def _switch(name: str) -> bool:
    value = os.environ.get(name, "0").lower()
    if value not in SWITCH:
        raise KpxError(f"{name} must be 1 or 0")
    return SWITCH[value]


def _group_paths(name: str) -> tuple[str, ...]:
    value = os.environ.get(name)
    if value is None:
        return ()
    groups = tuple(path for item in value.split(",") if (path := item.strip().strip("/")))
    if not groups:
        raise KpxError(f"{name} is set but names no group")
    return groups


def _directories(name: str) -> tuple[Path, ...]:
    directories = tuple(Path(item.strip()).expanduser() for item in os.environ.get(name, "").split(os.pathsep)
                        if item.strip())
    if not directories or not all(directory.is_absolute() for directory in directories):
        raise KpxError(f"KPX_MCP_FILES needs {name}: absolute directories separated by '{os.pathsep}'")
    return directories


def load_config() -> Config:
    return Config.from_env()
