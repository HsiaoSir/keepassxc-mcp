import datetime as dt
import fcntl
import json
import logging
import os
import time
import traceback
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Any, TextIO

from kpx_mcp.config import Config
from kpx_mcp.errors import describe_error

logger = logging.getLogger(__name__)
_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
_via: ContextVar[str] = ContextVar("via", default="cli")


class JsonFormatter(logging.Formatter):
    def __init__(self, db: Path) -> None:
        super().__init__()
        self.db = str(db)

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": dt.datetime.fromtimestamp(record.created).astimezone().isoformat(timespec="milliseconds"),
            "level": "WARN" if record.levelno == logging.WARNING else record.levelname,
            "module": record.name,
            "op": record.getMessage(),
            "request_id": _request_id.get(),
            "via": _via.get(),
            "db": self.db,
            **getattr(record, "details", {}),
        }
        if record.exc_info and record.exc_info[1]:
            error = record.exc_info[1]
            entry["error_type"] = type(error).__name__
            entry["error"] = describe_error(error)
            entry["stack"] = [f"{frame.filename}:{frame.lineno} {frame.name}"
                              for frame in traceback.extract_tb(error.__traceback__)]
        return json.dumps(entry, ensure_ascii=False)


class OperationLogHandler(TimedRotatingFileHandler):
    def __init__(self, path: Path, retention_days: int) -> None:
        self.retention_days = retention_days
        super().__init__(path, when="midnight", encoding="utf-8")

    def _open(self) -> TextIO:
        return open(self.baseFilename, self.mode, encoding=self.encoding,
                    opener=lambda path, flags: os.open(path, flags, 0o600))

    def doRollover(self) -> None:
        directory = os.open(Path(self.baseFilename).parent, os.O_RDONLY)
        try:
            fcntl.flock(directory, fcntl.LOCK_EX)
            if self._rotated_by_another_process():
                self.stream.close()
                self.stream = self._open()
                self.rolloverAt = self.computeRollover(int(time.time()))
            else:
                super().doRollover()
            self._delete_expired()
        finally:
            os.close(directory)

    def _rotated_by_another_process(self) -> bool:
        try:
            current = os.stat(self.baseFilename)
        except FileNotFoundError:
            return True
        return not os.path.samestat(current, os.fstat(self.stream.fileno()))

    def _delete_expired(self) -> None:
        oldest = (dt.date.today() - dt.timedelta(days=self.retention_days)).isoformat()
        current = Path(self.baseFilename)
        for path in current.parent.glob(f"{current.name}.????-??-??"):
            if path.name.removeprefix(f"{current.name}.") < oldest:
                path.unlink(missing_ok=True)


def details(**fields: Any) -> dict[str, dict[str, Any]]:
    return {"details": fields}


def configure(config: Config) -> None:
    root = logging.getLogger("kpx_mcp")
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()
    config.log_file.parent.mkdir(parents=True, exist_ok=True)
    handler = OperationLogHandler(config.log_file, config.log_retention_days)
    handler.setFormatter(JsonFormatter(config.db))
    root.addHandler(handler)
    root.setLevel(config.log_level)
    root.propagate = False
    logger.debug("config_loaded", extra=details(
        keyfile=str(config.keyfile) if config.keyfile else None, password_set=config.password is not None,
        backup_dir=str(config.backup_dir), log_level=config.log_level,
        log_retention_days=config.log_retention_days))


def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


def elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


@contextmanager
def request(via: str, name: str, request_id: str) -> Iterator[None]:
    id_token, via_token = _request_id.set(request_id), _via.set(via)
    started = time.perf_counter()
    try:
        yield
        logger.info("request_done", extra=details(request=name, duration_ms=elapsed_ms(started)))
    except Exception:
        logger.error("request_failed", exc_info=True,
                     extra=details(request=name, duration_ms=elapsed_ms(started)))
        raise
    finally:
        _request_id.reset(id_token)
        _via.reset(via_token)
