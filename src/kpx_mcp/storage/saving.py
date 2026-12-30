import datetime as dt
import hashlib
import logging
import os
import re
import stat
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from kpx_mcp.errors import KpxError
from kpx_mcp.log import details
from kpx_mcp.storage.files import make_private_directory

logger = logging.getLogger(__name__)
PREVIOUS_VERSIONS = 10
_SHARING_RETRY_SECONDS = 5
_TEMPORARY_SUFFIX = ".kpx-tmp"


def read_database(path: Path) -> bytes:
    return _while_shared(path.read_bytes)


def replace_database(path: Path, opened: bytes, new: bytes, verify: Callable[[bytes], None],
                     previous_directory: Path) -> None:
    require_unchanged(path, opened)
    _remove_abandoned(path.parent, f".{path.name}.")
    temporary = _write_synced(path.parent, f".{path.name}.", new)
    try:
        _copy_permissions(path, temporary)
        verify(read_database(temporary))
        previous = _keep_previous(path, opened, previous_directory)
        try:
            _while_shared(lambda: _replace(temporary, path, opened))
        except Exception:
            previous.unlink(missing_ok=True)
            raise
    finally:
        temporary.unlink(missing_ok=True)
    _sync_directory(path.parent)
    _limit_previous(path, previous_directory)


def create_database_file(path: Path, new: bytes) -> None:
    _remove_abandoned(path.parent, f".{path.name}.")
    temporary = _write_synced(path.parent, f".{path.name}.", new)
    try:
        _while_shared(lambda: os.replace(temporary, path))
    finally:
        temporary.unlink(missing_ok=True)
    _sync_directory(path.parent)


def _remove_abandoned(directory: Path, prefix: str) -> None:
    pattern = re.compile(rf"{re.escape(prefix)}[a-z0-9_]{{8}}{re.escape(_TEMPORARY_SUFFIX)}")
    for candidate in directory.iterdir():
        if pattern.fullmatch(candidate.name):
            candidate.unlink(missing_ok=True)


def _replace(temporary: Path, path: Path, opened: bytes) -> None:
    require_unchanged(path, opened)
    os.replace(temporary, path)


def require_unchanged(path: Path, opened: bytes) -> None:
    try:
        current = path.read_bytes()
    except FileNotFoundError:
        current = None
    if current != opened:
        raise KpxError("vault changed on disk during the operation; nothing saved, retry")


def _while_shared[T](operation: Callable[[], T]) -> T:
    deadline = time.monotonic() + _SHARING_RETRY_SECONDS
    while True:
        try:
            return operation()
        except PermissionError:
            if os.name != "nt" or time.monotonic() >= deadline:
                raise
        time.sleep(0.02)


def _write_synced(directory: Path, prefix: str, data: bytes) -> Path:
    descriptor, name = tempfile.mkstemp(dir=directory, prefix=prefix, suffix=_TEMPORARY_SUFFIX)
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
    except BaseException:
        os.unlink(name)
        raise
    return Path(name)


def _copy_permissions(source: Path, target: Path) -> None:
    if sys.platform == "win32":
        return
    wanted, actual = source.stat(), target.stat()
    mode = stat.S_IMODE(wanted.st_mode)
    if wanted.st_gid != actual.st_gid:
        try:
            os.chown(target, -1, wanted.st_gid)
        except PermissionError:
            mode &= 0o700
            logger.warning("group_not_kept", extra=details(target=str(source)))
    target.chmod(mode)


def _sync_directory(directory: Path) -> None:
    if os.name == "nt":
        return
    try:
        descriptor = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    except OSError:
        logger.warning("directory_not_synced", exc_info=True, extra=details(target=str(directory)))


def _version_prefix(path: Path) -> str:
    return f"{path.stem}-{hashlib.sha256(os.fsencode(path)).hexdigest()[:8]}-"


def _keep_previous(path: Path, opened: bytes, directory: Path) -> Path:
    make_private_directory(directory)
    _remove_abandoned(directory, f".{_version_prefix(path)}")
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%S%fZ")
    kept = directory / f"{_version_prefix(path)}{stamp}.kdbx"
    temporary = _write_synced(directory, f".{_version_prefix(path)}", opened)
    try:
        os.replace(temporary, kept)
    finally:
        temporary.unlink(missing_ok=True)
    return kept


def _limit_previous(path: Path, directory: Path) -> None:
    pattern = re.compile(rf"{re.escape(_version_prefix(path))}\d{{8}}T\d{{12}}Z\.kdbx")
    try:
        versions = sorted(p for p in directory.iterdir() if pattern.fullmatch(p.name))
        for outdated in versions[:-PREVIOUS_VERSIONS]:
            outdated.unlink(missing_ok=True)
    except OSError:
        logger.warning("previous_versions_not_limited", exc_info=True, extra=details(target=str(directory)))
