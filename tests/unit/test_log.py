import datetime as dt
import json
import logging
import os
import stat
from dataclasses import replace

import pytest

from kpx_mcp.config import Config, load_config
from kpx_mcp.errors import KpxError
from kpx_mcp.log import OperationLogHandler, configure, details, request

logger = logging.getLogger("kpx_mcp.test")


@pytest.fixture
def config(tmp_path):
    return replace(Config.from_env(), db=tmp_path / "t.kdbx", log_file=tmp_path / "operations.log",
                   log_level="INFO", log_retention_days=365)


def entries(config):
    return [json.loads(line) for line in config.log_file.read_text().splitlines()]


def test_entry_carries_request_context(config):
    configure(config)
    with request("mcp", "kp_get_entry", "abc123"):
        logger.info("read", extra=details(target="A/b"))
    read, done = entries(config)
    assert (read["op"], read["level"], read["module"], read["target"]) == ("read", "INFO", "kpx_mcp.test", "A/b")
    assert read["request_id"] == done["request_id"] == "abc123" and read["via"] == "mcp"
    assert dt.datetime.fromisoformat(read["ts"]).tzinfo
    assert done["op"] == "request_done" and done["duration_ms"] >= 0
    assert stat.S_IMODE(os.stat(config.log_file).st_mode) == 0o600


def test_failure_is_logged_once_with_stack(config):
    configure(config)
    with pytest.raises(KpxError), request("cli", "get", "r1"):
        raise KpxError("entry not found: A/b")
    [failed] = entries(config)
    assert failed["level"] == "ERROR" and failed["error_type"] == "KpxError"
    assert failed["error"] == "entry not found: A/b" and "test_log.py" in failed["stack"][-1]


def test_unexpected_error_text_is_never_logged(config):
    configure(config)
    with pytest.raises(ValueError), request("cli", "get", "r1"):
        raise ValueError("hunter2-secret")
    assert "hunter2" not in config.log_file.read_text()


def test_level_is_configurable(config, monkeypatch):
    configure(replace(config, log_level="ERROR"))
    logger.info("quiet")
    assert entries(config) == []
    monkeypatch.setenv("KPX_LOG_LEVEL", "loud")
    with pytest.raises(KpxError, match="KPX_LOG_LEVEL"):
        load_config()


def yesterday_log(config):
    config.log_file.write_text("old\n")
    yesterday = dt.datetime.now() - dt.timedelta(days=1)
    os.utime(config.log_file, (yesterday.timestamp(), yesterday.timestamp()))
    return config.log_file.with_name(f"operations.log.{yesterday:%Y-%m-%d}")


def test_daily_rotation_deletes_only_expired_files(config):
    rotated = yesterday_log(config)
    today = dt.date.today()
    expired = config.log_file.with_name(f"operations.log.{today - dt.timedelta(days=366)}")
    kept = config.log_file.with_name(f"operations.log.{today - dt.timedelta(days=365)}")
    expired.write_text("x")
    kept.write_text("x")
    configure(config)
    logger.info("new")
    assert rotated.read_text() == "old\n" and [e["op"] for e in entries(config)] == ["new"]
    assert kept.exists() and not expired.exists()


def test_rotation_by_another_process_is_followed(config):
    rotated = yesterday_log(config)
    first, second = (OperationLogHandler(config.log_file, 365) for _ in range(2))
    for handler, text in ((first, "first"), (second, "second")):
        handler.emit(logging.LogRecord("kpx_mcp", logging.INFO, "", 0, text, None, None))
        handler.close()
    assert rotated.read_text() == "old\n"
    assert config.log_file.read_text() == "first\nsecond\n"
