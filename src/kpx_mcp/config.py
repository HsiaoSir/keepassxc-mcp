import os
import shlex
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Self

from kpx_mcp.errors import KpxError
from kpx_mcp.settings_file import Settings, read_settings, settings_path

PATH_VARIABLES = {"database": "KPX_DB", "keyfile": "KPX_KEYFILE", "backup_dir": "KPX_BACKUP_DIR"}
SKIP_GROUPS = "KPX_HOST_SKIP_GROUPS"
FORMER_DATABASE = Path("Vaults", "ai.kdbx")
FORMER_KEYFILE = Path(".config", "kpx", "ai.key")

LOG_LEVELS = ("DEBUG", "INFO", "WARN", "ERROR")
MAX_MCP_CACHE_SECONDS = 900
SWITCH = {"1": True, "true": True, "0": False, "false": False}


@dataclass(frozen=True)
class Config:
    database: Path | None = None
    keyfile: Path | None = None
    password: str | None = field(default=None, repr=False)
    chosen_backup_dir: Path | None = None
    lock_timeout_seconds: int = 60
    log_file: Path = Path()
    log_level: str = "INFO"
    log_retention_days: int = 365
    host_skip_groups: tuple[str, ...] = ()
    mcp_write: bool = False
    mcp_reveal: bool = False
    mcp_groups: tuple[str, ...] = ()
    mcp_files: bool = False
    mcp_file_dirs: tuple[Path, ...] = ()
    mcp_cache_seconds: int = 0
    sources: Mapping[str, str] = field(default_factory=dict)

    @property
    def db(self) -> Path:
        if self.database is None:
            raise KpxError(no_database_configured())
        return self.database

    @property
    def backup_dir(self) -> Path:
        return self.chosen_backup_dir or self.db.parent / "backups"

    @classmethod
    def load(cls) -> Self:
        stored = _stored_settings()
        paths, sources = _paths(stored)
        skipped = os.environ.get(SKIP_GROUPS)
        sources["host_skip_groups"] = (SKIP_GROUPS if skipped is not None else
                                       str(settings_path()) if "host_skip_groups" in stored else "default")
        return cls(
            database=paths["database"],
            keyfile=paths["keyfile"],
            password=os.environ.get("KPX_PASSWORD") or None,
            chosen_backup_dir=paths["backup_dir"],
            lock_timeout_seconds=_positive_int("KPX_LOCK_TIMEOUT", "60"),
            log_file=_log_file(),
            log_level=_log_level(os.environ.get("KPX_LOG_LEVEL", "INFO")),
            log_retention_days=_positive_int("KPX_LOG_RETENTION_DAYS", "365"),
            host_skip_groups=stored.get("host_skip_groups", ()) if skipped is None else _names(skipped),
            mcp_write=_switch("KPX_MCP_WRITE"),
            mcp_reveal=_switch("KPX_MCP_REVEAL"),
            mcp_groups=_group_paths("KPX_MCP_GROUPS"),
            mcp_files=(files := _switch("KPX_MCP_FILES")),
            mcp_file_dirs=_directories("KPX_MCP_FILE_DIRS") if files else (),
            mcp_cache_seconds=_cache_seconds("KPX_MCP_CACHE_SECONDS"),
            sources=sources,
        )

    @classmethod
    def without_settings(cls) -> Self:
        return cls(log_file=_log_file())


def _stored_settings() -> Settings:
    stored = read_settings()
    chosen = os.environ.get("KPX_DB")
    other = chosen and "database" in stored and not _same_file(chosen, stored["database"])
    return {} if other else stored


def _paths(stored: Settings) -> tuple[dict[str, Path | None], dict[str, str]]:
    chosen = {name: os.environ.get(variable) for name, variable in PATH_VARIABLES.items()}
    saved = {name: value for name, value in stored.items() if isinstance(value, Path)}
    paths: dict[str, Path | None] = {}
    sources: dict[str, str] = {}
    for name, variable in PATH_VARIABLES.items():
        value = chosen[name]
        if value or (name == "keyfile" and value is not None):
            paths[name], sources[name] = Path(value).expanduser() if value else None, variable
        elif name in saved:
            paths[name], sources[name] = saved[name], str(settings_path())
        else:
            paths[name], sources[name] = None, "default" if name == "backup_dir" else "not set"
    return paths, sources


def _same_file(first: str, second: Path) -> bool:
    return Path(first).expanduser().resolve() == second.resolve()


def _log_file() -> Path:
    state = os.environ.get("KPX_STATE_DIR", Path.home() / ".local" / "state" / "kpx")
    return Path(os.environ.get("KPX_LOG", Path(state) / "operations.log")).expanduser()


def no_database_configured() -> str:
    message = ("no database is configured. For an existing one, run: kpx config /path/to/Passwords.kdbx "
               "(add --keyfile PATH if it has a key file). To create one, run: "
               "kpx init /path/to/Passwords.kdbx --password. KPX_DB also works")
    database = Path.home() / FORMER_DATABASE
    if not database.is_file():
        return message
    return f"{message}. The former default location has a database; to use it, run: {_config_command(database)}"


def former_keyfile_hint(config: Config) -> str:
    if config.keyfile or not (Path.home() / FORMER_KEYFILE).is_file():
        return ""
    return f". The former default key file is no longer used by itself; to use it, run: {_config_command(config.db)}"


def _config_command(database: Path) -> str:
    keyfile = Path.home() / FORMER_KEYFILE
    words = ["kpx", "config", str(database), *(["--keyfile", str(keyfile)] if keyfile.is_file() else [])]
    return subprocess.list2cmdline(words) if os.name == "nt" else shlex.join(words)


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


def _cache_seconds(name: str) -> int:
    value = os.environ.get(name, "0")
    if not value.isdecimal() or int(value) > MAX_MCP_CACHE_SECONDS:
        raise KpxError(f"{name} must be a whole number from 0 to {MAX_MCP_CACHE_SECONDS}")
    return int(value)


def _switch(name: str) -> bool:
    value = os.environ.get(name, "0").lower()
    if value not in SWITCH:
        raise KpxError(f"{name} must be 1 or 0")
    return SWITCH[value]


def _names(value: str) -> tuple[str, ...]:
    return tuple(path for item in value.split(",") if (path := item.strip().strip("/")))


def _group_paths(name: str) -> tuple[str, ...]:
    value = os.environ.get(name)
    if value is None:
        return ()
    groups = _names(value)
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
    return Config.load()
