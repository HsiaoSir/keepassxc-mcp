import json
import logging
import os
from pathlib import Path

from kpx_mcp.config import PATH_VARIABLES, SKIP_GROUPS, load_config
from kpx_mcp.errors import KpxError
from kpx_mcp.log import details
from kpx_mcp.settings_file import Settings, read_settings, settings_path
from kpx_mcp.storage.files import make_private_directory, write_private

logger = logging.getLogger(__name__)


def use_database(database: str | None = None, keyfile: str | None = None, backup_dir: str | None = None,
                 host_skip_groups: list[str] | None = None) -> dict:
    stored = read_settings()
    wanted = stored.copy()
    if database is not None:
        path = _existing_file(database, "database", "; to create one, run kpx init PATH")
        if "database" in stored and stored["database"].resolve() != path.resolve():
            wanted = {}
        wanted["database"] = path
    if keyfile:
        wanted["keyfile"] = _existing_file(keyfile, "key file")
    if backup_dir:
        wanted["backup_dir"] = absolute_path(backup_dir)
        if wanted["backup_dir"].is_file():
            raise KpxError(f"{wanted['backup_dir']} is a file, not a folder")
    if keyfile == "":
        wanted.pop("keyfile", None)
    if backup_dir == "":
        wanted.pop("backup_dir", None)
    if host_skip_groups is not None:
        wanted["host_skip_groups"] = tuple(g for group in host_skip_groups if (g := group.strip("/ ")))
        if not wanted["host_skip_groups"]:
            del wanted["host_skip_groups"]
    if wanted != stored:
        _save(wanted)
    return current_settings()


def remember_new_database(database: Path, keyfile: Path | None) -> dict:
    stored = read_settings()
    if "database" in stored and stored["database"].resolve() != database.resolve():
        return {"saved": False, "reason": f"{settings_path()} still names {stored['database']}; "
                                          "run kpx config PATH to switch"}
    wanted: Settings = {"database": database}
    if keyfile:
        wanted["keyfile"] = keyfile
    if "backup_dir" in stored:
        wanted["backup_dir"] = stored["backup_dir"]
    if "host_skip_groups" in stored:
        wanted["host_skip_groups"] = stored["host_skip_groups"]
    _save(wanted)
    overridden = {name: text for name, text in current_settings().items() if name == "warning"}
    return {"saved": True, "file": str(settings_path())} | overridden


def current_settings() -> dict:
    c = load_config()
    values = {"database": c.database, "keyfile": c.keyfile, "backup_dir": c.backup_dir if c.database else None}
    shown: dict[str, object] = {name: str(value) if value else None for name, value in values.items()}
    shown["host_skip_groups"] = list(c.host_skip_groups)
    overrides = [variable for variable in (*PATH_VARIABLES.values(), SKIP_GROUPS) if variable in c.sources.values()]
    return {"file": str(settings_path()), "exists": settings_path().is_file(),
            "settings": {name: {"value": value, "source": c.sources[name]}
                         for name, value in shown.items()},
            **({"warning": f"{', '.join(overrides)} in this environment takes precedence over the file"}
               if overrides else {})}


def _save(settings: Settings) -> None:
    stored = {name: str(value) if isinstance(value, Path) else value for name, value in settings.items()}
    text = json.dumps(stored, ensure_ascii=False, indent=2) + "\n"
    target = settings_path().resolve()
    make_private_directory(target.parent)
    write_private(target, text.encode(), overwrite=True)
    logger.info("settings_saved", extra=details(target=str(target), fields=list(settings)))


def absolute_path(path: str) -> Path:
    return Path(os.path.abspath(Path(path).expanduser()))


def _existing_file(path: str, kind: str, advice: str = "") -> Path:
    found = absolute_path(path)
    if not found.is_file():
        raise KpxError(f"no {kind} at {found}{advice}")
    return found
