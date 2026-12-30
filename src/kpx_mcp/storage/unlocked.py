import gc
import logging
import threading
import time
from collections.abc import Callable, Generator
from contextlib import contextmanager
from contextvars import ContextVar, copy_context
from dataclasses import dataclass, field
from pathlib import Path

from pykeepass import PyKeePass

from kpx_mcp.log import details

logger = logging.getLogger(__name__)
_seconds: ContextVar[int] = ContextVar("keep_unlocked_seconds", default=0)


@contextmanager
def keep_unlocked(seconds: int) -> Generator[None]:
    token = _seconds.set(seconds)
    try:
        yield
    finally:
        _seconds.reset(token)


def seconds_to_keep() -> int:
    return _seconds.get()


@dataclass(frozen=True)
class Origin:
    seconds: int
    database: Path
    content: bytes = field(repr=False)
    password: str | None = field(repr=False)
    keyfile: bytes | None = field(repr=False)


@dataclass(frozen=True)
class _Kept:
    kp: PyKeePass
    origin: Origin
    unlocked_at: float
    timer: threading.Timer

    def matches(self, origin: Origin) -> bool:
        return origin == self.origin and 0 <= time.time() - self.unlocked_at < origin.seconds


class UnlockedDatabase:
    def __init__(self) -> None:
        self._one_user = threading.RLock()
        self._kept: _Kept | None = None

    @contextmanager
    def use(self, read_origin: Callable[[], Origin], still_unlocks: Callable[[PyKeePass], bool],
            unlock: Callable[[Origin], PyKeePass]) -> Generator[PyKeePass]:
        with self._one_user:
            yield self._current(read_origin, still_unlocks, unlock)

    def forget(self, reason: str) -> None:
        with self._one_user:
            if self._kept is not None:
                self._kept.timer.cancel()
                self._kept = None
                gc.collect()
                logger.debug("vault_forgotten", extra=details(reason=reason))

    def _current(self, read_origin: Callable[[], Origin], still_unlocks: Callable[[PyKeePass], bool],
                 unlock: Callable[[Origin], PyKeePass]) -> PyKeePass:
        try:
            origin = read_origin()
            if self._kept and self._kept.matches(origin) and still_unlocks(self._kept.kp):
                return self._kept.kp
        except Exception:
            self.forget("not_accessible")
            raise
        self.forget("outdated")
        kp = unlock(origin)
        self._keep(kp, origin)
        return kp

    def _keep(self, kp: PyKeePass, origin: Origin) -> None:
        timer = threading.Timer(origin.seconds, copy_context().run, (self._expire,))
        timer.daemon = True
        self._kept = _Kept(kp, origin, time.time(), timer)
        timer.start()

    def _expire(self) -> None:
        with self._one_user:
            if self._kept and self._kept.timer is threading.current_thread():
                self.forget("expired")
