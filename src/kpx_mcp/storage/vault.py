import datetime as dt
import logging
import os
import secrets
import shutil
import time
from collections.abc import Iterator
from contextlib import contextmanager

from pykeepass import PyKeePass, create_database

from kpx_mcp.config import Config, load_config
from kpx_mcp.errors import KpxError
from kpx_mcp.log import details, elapsed_ms

logger = logging.getLogger(__name__)


def init_vault(c: Config | None = None) -> dict:
    c = c or load_config()
    created = []
    if c.db.exists():
        if c.keyfile and not c.keyfile.exists():
            raise KpxError(f"database {c.db} exists but key file {c.keyfile} is missing")
        return {"db": str(c.db), "keyfile": str(c.keyfile), "created": []}
    c.db.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(c.db.parent, 0o700)
    if c.keyfile:
        c.keyfile.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(c.keyfile.parent, 0o700)
        if not c.keyfile.exists():
            fd = os.open(c.keyfile, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
            with os.fdopen(fd, "wb") as f:
                f.write(secrets.token_bytes(128))
            created.append(str(c.keyfile))
    if not c.keyfile and not c.password:
        raise KpxError("need a key file or KPX_PASSWORD to create a database")

    create_database(str(c.db), password=c.password,
                    keyfile=str(c.keyfile) if c.keyfile else None)
    os.chmod(c.db, 0o600)
    created.append(str(c.db))
    logger.info("init", extra=details(target=str(c.db)))
    return {"db": str(c.db), "keyfile": str(c.keyfile) if c.keyfile else None, "created": created}


def open_vault(c: Config) -> PyKeePass:
    if not c.db.exists():
        init_vault(c)
    started = time.perf_counter()
    try:
        kp = PyKeePass(str(c.db), password=c.password,
                       keyfile=str(c.keyfile) if c.keyfile else None)
    except Exception as e:
        raise KpxError(f"cannot open {c.db}: {type(e).__name__}") from e
    logger.debug("vault_opened", extra=details(duration_ms=elapsed_ms(started)))
    return kp


@contextmanager
def vault(write: bool = False, c: Config | None = None) -> Iterator[PyKeePass]:
    c = c or load_config()
    kp = open_vault(c)
    mtime = c.db.stat().st_mtime_ns
    if write and kp.version[0] < 4:
        raise KpxError("vault is KDBX 3; open it in KeePassXC and save as KDBX 4 "
                       "(Database > Database Security > Encryption) before writing")
    yield kp
    if write:
        if c.db.stat().st_mtime_ns != mtime:
            raise KpxError("vault changed on disk during the operation; nothing saved, retry")
        purge_unused_binaries(kp)
        kp.save()
        os.chmod(c.db, 0o600)


def purge_unused_binaries(kp: PyKeePass) -> int:
    used = {int(r) for r in kp.tree.xpath("//Binary/Value/@Ref")}
    orphans = [i for i in range(len(kp.binaries)) if i not in used]
    for i in reversed(orphans):
        kp.delete_binary(i)
    return len(orphans)


def backup(c: Config, reason: str) -> str:
    c.backup_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(c.backup_dir, 0o700)
    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest = c.backup_dir / f"{c.db.stem}-{ts}-{reason}.kdbx"
    shutil.copy2(c.db, dest)
    os.chmod(dest, 0o600)
    return str(dest)
