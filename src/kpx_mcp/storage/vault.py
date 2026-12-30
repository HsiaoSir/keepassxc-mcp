import datetime as dt
import logging
import os
import secrets
import shutil
import time
from collections.abc import Iterator
from contextlib import contextmanager

from pykeepass import PyKeePass, create_database
from pykeepass.exceptions import CredentialsError

from kpx_mcp.config import Config, load_config
from kpx_mcp.errors import KpxError
from kpx_mcp.integrations.keychain import read_password
from kpx_mcp.log import details, elapsed_ms
from kpx_mcp.storage.files import make_private_directory, write_private

logger = logging.getLogger(__name__)


def init_vault(c: Config | None = None, password: str | None = None) -> dict:
    c = c or load_config()
    password = password or c.password
    created = []
    if c.db.exists():
        if c.keyfile and not c.keyfile.exists():
            raise KpxError(f"database {c.db} exists but key file {c.keyfile} is missing")
        return {"db": str(c.db), "keyfile": str(c.keyfile) if c.keyfile else None, "created": []}
    keyfile = c.keyfile or (None if password else c.new_keyfile)
    if not keyfile and not password:
        raise KpxError("need a key file or a master password to create a database")
    make_private_directory(c.db.parent)
    if keyfile and not keyfile.exists():
        make_private_directory(keyfile.parent)
        write_private(keyfile, secrets.token_bytes(128), overwrite=False)
        os.chmod(keyfile, 0o400)
        created.append(str(keyfile))
    create_database(str(c.db), password=password, keyfile=str(keyfile) if keyfile else None)
    os.chmod(c.db, 0o600)
    created.append(str(c.db))
    logger.info("init", extra=details(target=str(c.db)))
    return {"db": str(c.db), "keyfile": str(keyfile) if keyfile else None, "created": created}


def open_vault(c: Config) -> PyKeePass:
    _require_database(c)
    if c.password or c.keyfile:
        try:
            return _unlock(c, c.password)
        except CredentialsError:
            if c.password:
                raise _wrong_credentials(c) from None
    password = read_password(c.db)
    if not password:
        raise _wrong_credentials(c) if c.keyfile else KpxError(
            f"no master password or key file for {c.db}; run kpx login or set KPX_KEYFILE")
    try:
        return _unlock(c, password)
    except CredentialsError:
        raise _wrong_credentials(c) from None


def _unlock(c: Config, password: str | None) -> PyKeePass:
    started = time.perf_counter()
    try:
        kp = PyKeePass(str(c.db), password=password, keyfile=str(c.keyfile) if c.keyfile else None)
    except (CredentialsError, FileNotFoundError):
        raise
    except Exception as e:
        raise KpxError(f"cannot open {c.db}: {type(e).__name__}") from e
    logger.debug("vault_opened", extra=details(duration_ms=elapsed_ms(started)))
    return kp


def _require_database(c: Config) -> None:
    if not c.db.is_file():
        raise KpxError(f"no database at {c.db}; check KPX_DB, or run kpx init to create one")


def _wrong_credentials(c: Config) -> KpxError:
    return KpxError(f"wrong master password or key file for {c.db}; run kpx login or check KPX_KEYFILE")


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
    _require_database(c)
    make_private_directory(c.backup_dir)
    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest = c.backup_dir / f"{c.db.stem}-{ts}-{reason}.kdbx"
    shutil.copy2(c.db, dest)
    os.chmod(dest, 0o600)
    return str(dest)
