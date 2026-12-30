import json
import logging
import os
from pathlib import Path

from kpx_mcp.config import PATH_VARIABLES, load_config
from kpx_mcp.errors import KpxError
from kpx_mcp.log import details
from kpx_mcp.settings_file import read_settings, settings_path
from kpx_mcp.storage.files import make_private_directory, write_private

logger = logging.getLogger(__name__)


def use_database(database: str | None = None, keyfile: str | None = None, backup_dir: str | None = None) -> dict:
    stored = read_settings()
    wanted = dict(stored)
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
    for name, value in (("keyfile", keyfile), ("backup_dir", backup_dir)):
        if value == "":
            wanted.pop(name, None)
    if wanted != stored:
        _save(wanted)
    return current_settings()


def remember_new_database(database: Path, keyfile: Path | None) -> dict:
    stored = read_settings()
    if "database" in stored and stored["database"].resolve() != database.resolve():
        return {"saved": False, "reason": f"{settings_path()} still names {stored['database']}; "
                                          "run kpx config PATH to switch"}
    _save({"database": database} | ({"keyfile": keyfile} if keyfile else {})
          | {name: path for name, path in stored.items() if name == "backup_dir"})
    overridden = {name: text for name, text in current_settings().items() if name == "warning"}
    return {"saved": True, "file": str(settings_path())} | overridden


def current_settings() -> dict:
    c = load_config()
    values = {"database": c.database, "keyfile": c.keyfile, "backup_dir": c.backup_dir if c.database else None}
    overrides = [variable for variable in PATH_VARIABLES.values() if variable in c.sources.values()]
    return {"file": str(settings_path()), "exists": settings_path().is_file(),
            "settings": {name: {"value": str(value) if value else None, "source": c.sources[name]}
                         for name, value in values.items()},
            **({"warning": f"{', '.join(overrides)} in this environment takes precedence over the file"}
               if overrides else {})}


def _save(settings: dict[str, Path]) -> None:
    text = json.dumps({name: str(path) for name, path in settings.items()}, ensure_ascii=False, indent=2) + "\n"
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
