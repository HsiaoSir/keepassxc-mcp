import os
import re
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from kpx_mcp.config import Config
from kpx_mcp.errors import KpxError
from kpx_mcp.settings_file import settings_path

_limits: ContextVar[Config | None] = ContextVar("file_limits", default=None)
_UNSAFE_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]|[. ]$|^(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\.|$)', re.I)


@contextmanager
def files_limited_by(config: Config) -> Generator[None]:
    token = _limits.set(config)
    try:
        yield
    finally:
        _limits.reset(token)


def allowed_path(path: str | Path) -> Path:
    wanted = Path(path).expanduser()
    config = _limits.get()
    if config is None:
        return wanted
    real = wanted.resolve()
    directories = [directory.resolve() for directory in config.mcp_file_dirs] if config.mcp_files else []
    if (".." in wanted.parts or not wanted.is_absolute() or _names_a_stream(real)
            or not any(real.is_relative_to(directory) for directory in directories)):
        raise KpxError(f"{path} is not allowed: use an absolute path, without '..', "
                       "in a directory named in KPX_MCP_FILE_DIRS")
    if _belongs_to_database(real, config):
        raise KpxError(f"{path} is not allowed: it belongs to the database, its backups, its log or the settings")
    return real


def is_allowed(path: Path) -> bool:
    try:
        allowed_path(path)
    except KpxError:
        return False
    return True


def safe_file_name(name: str) -> str:
    if not name or _UNSAFE_NAME.search(name):
        raise KpxError(f"attachment name {name!r} cannot be used as a file name; "
                       "give the full path of the new file instead of a directory")
    return name


def _names_a_stream(path: Path) -> bool:
    return os.name == "nt" and any(":" in part for part in path.parts[1:])


def _belongs_to_database(path: Path, config: Config) -> bool:
    db, log, settings = config.db.resolve(), config.log_file.resolve(), settings_path()
    reserved = [p for p in (db, config.db, config.keyfile, config.backup_dir) if p and p.exists()]
    if any(place.exists() and place.samefile(p) for place in (path, *path.parents) for p in reserved):
        return True
    if str(path).casefold() in (str(settings).casefold(), str(settings.resolve()).casefold()):
        return True
    name = path.name.casefold()
    return any(path.parent.exists() and own.parent.exists() and path.parent.samefile(own.parent)
               and name.startswith(prefix.casefold())
               for own, prefix in ((db, db.name), (db, f".{db.name}."), (log, log.name),
                                   (settings, settings.name), (settings.resolve(), settings.resolve().name)))
