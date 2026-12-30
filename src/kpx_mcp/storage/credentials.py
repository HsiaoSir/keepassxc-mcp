import logging
from dataclasses import replace
from pathlib import Path

from kpx_mcp.config import Config, load_config
from kpx_mcp.errors import KpxError
from kpx_mcp.integrations.keychain import delete_password, save_password
from kpx_mcp.log import details
from kpx_mcp.storage.settings import absolute_path, remember_new_database
from kpx_mcp.storage.vault import init_vault, open_vault

logger = logging.getLogger(__name__)


def login(password: str) -> dict:
    if not password:
        raise KpxError("the master password is empty")
    c = load_config()
    open_vault(replace(c, password=password))
    save_password(c.db, password)
    logger.info("login", extra=details(target=str(c.db)))
    return {"db": str(c.db), "saved": True}


def logout() -> dict:
    c = load_config()
    removed = delete_password(c.db)
    logger.info("logout", extra=details(target=str(c.db), removed=removed))
    return {"db": str(c.db), "removed": removed}


def init_database(database: str | None = None, keyfile: str | None = None, password: str | None = None) -> dict:
    if password == "":
        raise KpxError("the master password is empty")
    c = load_config()
    if database is None:
        if keyfile:
            raise KpxError("--keyfile needs the path of the new database")
        return _init(c, password)
    target = absolute_path(database)
    if target.exists():
        raise KpxError(f"{target} already exists; to use it, run kpx config PATH")
    chosen: Path | None = absolute_path(keyfile) if keyfile else None
    created = _init(replace(c, database=target, keyfile=chosen), password)
    return created | {"settings": remember_new_database(target, chosen)}


def _init(c: Config, password: str | None) -> dict:
    if password:
        if c.db.exists():
            raise KpxError(f"database {c.db} already exists; run kpx login")
        save_password(c.db, password)
    return init_vault(c, password)
