import os
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from kpx_mcp.errors import KpxError

LOG_LEVELS = ("DEBUG", "INFO", "WARN", "ERROR")


@dataclass
class Config:
    db: Path
    keyfile: Path | None
    password: str | None
    backup_dir: Path
    log_file: Path
    log_level: str
    log_retention_days: int

    @classmethod
    def from_env(cls) -> Self:
        home = Path.home()
        db = Path(os.environ.get("KPX_DB", home / "Vaults" / "ai.kdbx")).expanduser()
        kf = os.environ.get("KPX_KEYFILE", str(home / ".config" / "kpx" / "ai.key"))
        state = Path(os.environ.get("KPX_STATE_DIR", home / ".local" / "state" / "kpx")).expanduser()
        return cls(
            db=db,
            keyfile=Path(kf).expanduser() if kf else None,
            password=os.environ.get("KPX_PASSWORD") or None,
            backup_dir=Path(os.environ.get("KPX_BACKUP_DIR", db.parent / "backups")).expanduser(),
            log_file=Path(os.environ.get("KPX_LOG", state / "operations.log")).expanduser(),
            log_level=_log_level(os.environ.get("KPX_LOG_LEVEL", "INFO")),
            log_retention_days=_positive_int("KPX_LOG_RETENTION_DAYS", "365"),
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


def load_config() -> Config:
    return Config.from_env()
