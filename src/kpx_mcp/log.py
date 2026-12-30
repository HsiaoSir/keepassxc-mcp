import datetime as dt
import json
import logging
import os
import time
import traceback
import uuid
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from kpx_mcp.config import Config
from kpx_mcp.errors import describe_error

logger = logging.getLogger(__name__)
_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
_via: ContextVar[str] = ContextVar("via", default="cli")


class JsonFormatter(logging.Formatter):
    def __init__(self, db: Path | None) -> None:
        super().__init__()
        self.db = str(db) if db else None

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


def daily_log_file(base: Path, day: dt.date) -> Path:
    return base.with_name(f"{base.name}.{day.isoformat()}")


class OperationLogHandler(logging.Handler):
    def __init__(self, path: Path, retention_days: int) -> None:
        super().__init__()
        self.path = path
        self.retention_days = retention_days
        self.cleaned_on: dt.date | None = None
        self._append("")

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._append(self.format(record) + "\n")
        except Exception:
            self.handleError(record)

    def _append(self, text: str) -> None:
        today = dt.date.today()
        with open(daily_log_file(self.path, today), "a", encoding="utf-8", newline="\n",
                  opener=lambda path, flags: os.open(path, flags, 0o600)) as file:
            file.write(text)
        if self.cleaned_on != today:
            self._delete_expired(today)
            self.cleaned_on = today

    def _delete_expired(self, today: dt.date) -> None:
        oldest = daily_log_file(self.path, today - dt.timedelta(days=self.retention_days))
        for path in self.path.parent.glob(f"{self.path.name}.????-??-??"):
            if path.name < oldest.name:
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
    handler.setFormatter(JsonFormatter(config.database))
    root.addHandler(handler)
    root.setLevel(config.log_level)
    root.propagate = False
    logger.debug("config_loaded", extra=details(
        keyfile=str(config.keyfile) if config.keyfile else None, password_set=config.password is not None,
        backup_dir=str(config.backup_dir) if config.database else None,
        sources=dict(config.sources), log_level=config.log_level,
        log_retention_days=config.log_retention_days, mcp_write=config.mcp_write,
        mcp_reveal=config.mcp_reveal, mcp_groups=config.mcp_groups,
        mcp_file_dirs=[str(directory) for directory in config.mcp_file_dirs],
        mcp_cache_seconds=config.mcp_cache_seconds))


def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


def elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


@contextmanager
def request(via: str, name: str, request_id: str) -> Generator[None]:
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
