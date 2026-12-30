import datetime as dt
import io
import logging
import os
import secrets
import shutil
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from pykeepass import PyKeePass, create_database
from pykeepass.exceptions import CredentialsError

from kpx_mcp.config import Config, former_keyfile_hint, load_config
from kpx_mcp.errors import KpxError
from kpx_mcp.integrations.keychain import read_password
from kpx_mcp.log import details, elapsed_ms
from kpx_mcp.storage.files import make_private_directory, write_private
from kpx_mcp.storage.lock import exclusive_lock
from kpx_mcp.storage.saving import create_database_file, read_database, replace_database, require_unchanged
from kpx_mcp.storage.unlocked import Origin, UnlockedDatabase, seconds_to_keep

logger = logging.getLogger(__name__)
_unlocked = UnlockedDatabase()


def init_vault(c: Config | None = None, password: str | None = None) -> dict:
    c = c or load_config()
    password = password or c.password
    if c.db.exists():
        return _existing_database(c)
    if not password and not c.keyfile:
        raise KpxError("a new database needs --password for a master password, or --keyfile PATH for a key file")
    make_private_directory(c.db.parent)
    with exclusive_lock(c.db, c.lock_timeout_seconds):
        return _existing_database(c) if c.db.exists() else _create_database(c, password)


def _existing_database(c: Config) -> dict:
    if c.keyfile and not c.keyfile.exists():
        raise KpxError(f"database {c.db} exists but key file {c.keyfile} is missing")
    return {"db": str(c.db), "keyfile": str(c.keyfile) if c.keyfile else None, "created": []}


def _create_database(c: Config, password: str | None) -> dict:
    created = []
    keyfile = c.keyfile
    if keyfile and not keyfile.exists():
        make_private_directory(keyfile.parent)
        write_private(keyfile, secrets.token_bytes(128), overwrite=False)
        os.chmod(keyfile, 0o400)
        created.append(str(keyfile))
    content = io.BytesIO()
    create_database(content, password=password, keyfile=str(keyfile) if keyfile else None)
    create_database_file(c.db.resolve(), content.getvalue())
    created.append(str(c.db))
    logger.info("init", extra=details(target=str(c.db)))
    return {"db": str(c.db), "keyfile": str(keyfile) if keyfile else None, "created": created}


def open_vault(c: Config) -> PyKeePass:
    _require_database(c)
    return _open(c, read_database(c.db))


def _origin(c: Config, seconds: int) -> Origin:
    _require_database(c)
    return Origin(seconds, c.db, read_database(c.db), c.password, c.keyfile.read_bytes() if c.keyfile else None)


def _still_unlocks(c: Config, kp: PyKeePass) -> bool:
    used: str | None = kp.password
    return used == c.password or used == read_password(c.db)


def _open(c: Config, content: bytes, keyfile: bytes | None = None) -> PyKeePass:
    if c.password or c.keyfile:
        try:
            return _unlock(c, c.password, content, keyfile)
        except CredentialsError:
            if c.password:
                raise _wrong_credentials(c) from None
    password = read_password(c.db)
    if not password:
        raise _wrong_credentials(c) if c.keyfile else KpxError(
            f"no master password or key file for {c.db}; run kpx login or set KPX_KEYFILE; "
            f"kpx config --keyfile PATH keeps it{former_keyfile_hint(c)}")
    try:
        return _unlock(c, password, content, keyfile)
    except CredentialsError:
        raise _wrong_credentials(c) from None


def _unlock(c: Config, password: str | None, content: bytes, keyfile: bytes | None) -> PyKeePass:
    started = time.perf_counter()
    path = str(c.keyfile) if c.keyfile else None
    try:
        kp = PyKeePass(io.BytesIO(content), password=password,
                       keyfile=path if keyfile is None else io.BytesIO(keyfile))
    except (CredentialsError, FileNotFoundError):
        raise
    except Exception as e:
        raise KpxError(f"cannot open {c.db}: {type(e).__name__}") from e
    logger.debug("vault_opened", extra=details(duration_ms=elapsed_ms(started)))
    return kp


def _require_database(c: Config) -> None:
    if not c.db.is_file():
        raise KpxError(f"no database at {c.db}; check the path with kpx config, or run kpx init to create one")


def _wrong_credentials(c: Config) -> KpxError:
    return KpxError(f"wrong master password or key file for {c.db}; run kpx login, or check the key file with "
                    f"kpx config{former_keyfile_hint(c)}")


@contextmanager
def vault(write: bool = False, c: Config | None = None) -> Generator[PyKeePass]:
    c = c or load_config()
    if write:
        try:
            with _writable_vault(c) as kp:
                yield kp
        finally:
            _unlocked.forget("write")
    elif seconds := seconds_to_keep():
        with _unlocked.use(lambda: _origin(c, seconds), lambda kp: _still_unlocks(c, kp),
                           lambda origin: _open(c, origin.content, origin.keyfile)) as kp:
            yield kp
    else:
        yield open_vault(c)


@contextmanager
def _writable_vault(c: Config) -> Generator[PyKeePass]:
    _require_database(c)
    path = c.db.resolve()
    with exclusive_lock(path, c.lock_timeout_seconds):
        opened = read_database(path)
        kp = _open(c, opened)
        if kp.version[0] < 4:
            raise KpxError("vault is KDBX 3; open it in KeePassXC and save as KDBX 4 "
                           "(Database > Database Security > Encryption) before writing")
        before = _content(kp)
        yield kp
        purge_unused_binaries(kp)
        if _content(kp) == before:
            require_unchanged(path, opened)
            logger.debug("vault_unchanged", extra=details(target=str(path)))
            return
        _save(c, kp, path, opened)


def _save(c: Config, kp: PyKeePass, path: Path, opened: bytes) -> None:
    started = time.perf_counter()
    new = io.BytesIO()
    kp.save(new)
    replace_database(path, opened, new.getvalue(), lambda written: _verify(kp, written),
                     c.backup_dir / "previous")
    logger.debug("vault_saved", extra=details(target=str(path), duration_ms=elapsed_ms(started)))


def _verify(kp: PyKeePass, written: bytes) -> None:
    try:
        saved = PyKeePass(io.BytesIO(written), password=kp.password, keyfile=kp.keyfile)
        intact = _content(saved) == _content(kp)
    except Exception as error:
        raise KpxError(f"the new version failed verification ({type(error).__name__}); nothing was saved") from error
    if not intact:
        raise KpxError("the new version failed verification (different content); nothing was saved")


def _content(kp: PyKeePass) -> tuple[bytes, list[bytes]]:
    xml = io.BytesIO()
    kp.tree.write_c14n(xml)
    return xml.getvalue(), kp.binaries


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
