import errno
import logging
import os
import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from kpx_mcp.errors import KpxError
from kpx_mcp.log import details, elapsed_ms

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

logger = logging.getLogger(__name__)
_RETRY_SECONDS = 0.05
_HELD_ELSEWHERE = {errno.EACCES, errno.EAGAIN, errno.EDEADLK}


@contextmanager
def exclusive_lock(database: Path, timeout_seconds: int) -> Generator[None]:
    database = database.resolve()
    lock_file = database.with_name(f".{database.name}.kpx-lock")
    descriptor = os.open(lock_file, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        _acquire(descriptor, database, timeout_seconds)
        try:
            yield
        finally:
            _release(descriptor)
    finally:
        os.close(descriptor)


def _acquire(descriptor: int, database: Path, timeout_seconds: int) -> None:
    started = time.perf_counter()
    while not _try_lock(descriptor, database):
        if time.perf_counter() - started >= timeout_seconds:
            raise KpxError(f"database {database} is busy, another kpx operation is writing to it; "
                           f"nothing was saved after waiting {timeout_seconds} seconds, retry")
        time.sleep(_RETRY_SECONDS)
    logger.debug("database_locked", extra=details(duration_ms=elapsed_ms(started)))


def _try_lock(descriptor: int, database: Path) -> bool:
    try:
        if sys.platform == "win32":
            msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        if error.errno in _HELD_ELSEWHERE:
            return False
        raise KpxError(f"cannot lock {database}: {error.strerror}; nothing was saved") from error
    return True


def _release(descriptor: int) -> None:
    if sys.platform == "win32":
        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
    else:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
