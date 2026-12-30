import logging
from dataclasses import replace

from kpx_mcp.config import load_config
from kpx_mcp.errors import KpxError
from kpx_mcp.integrations.keychain import delete_password, save_password
from kpx_mcp.log import details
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


def init_with_password(password: str) -> dict:
    if not password:
        raise KpxError("the master password is empty")
    c = load_config()
    if c.db.exists():
        raise KpxError(f"database {c.db} already exists; run kpx login")
    save_password(c.db, password)
    return init_vault(c, password)
