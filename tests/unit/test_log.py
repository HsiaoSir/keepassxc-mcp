import datetime as dt
import json
import logging
import os
import stat
from dataclasses import replace

import pytest

from kpx_mcp.config import Config, load_config
from kpx_mcp.errors import KpxError
from kpx_mcp.log import OperationLogHandler, configure, daily_log_file, details, request

logger = logging.getLogger("kpx_mcp.test")


@pytest.fixture
def config(tmp_path):
    return replace(Config.load(), database=tmp_path / "t.kdbx", log_file=tmp_path / "operations.log",
                   log_level="INFO", log_retention_days=365)


def current(config):
    return daily_log_file(config.log_file, dt.date.today())


def entries(config):
    return [json.loads(line) for line in current(config).read_text(encoding="utf-8").splitlines()]


def test_entry_carries_request_context(config):
    configure(config)
    with request("mcp", "kp_get_entry", "abc123"):
        logger.info("read", extra=details(target="A/b"))
    read, done = entries(config)
    assert (read["op"], read["level"], read["module"], read["target"]) == ("read", "INFO", "kpx_mcp.test", "A/b")
    assert read["request_id"] == done["request_id"] == "abc123" and read["via"] == "mcp"
    assert dt.datetime.fromisoformat(read["ts"]).tzinfo
    assert done["op"] == "request_done" and done["duration_ms"] >= 0
    assert os.name == "nt" or stat.S_IMODE(current(config).stat().st_mode) == 0o600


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
    assert "hunter2" not in current(config).read_text(encoding="utf-8")


def test_level_is_configurable(config, monkeypatch):
    configure(replace(config, log_level="ERROR"))
    logger.info("quiet")
    assert entries(config) == []
    monkeypatch.setenv("KPX_LOG_LEVEL", "loud")
    with pytest.raises(KpxError, match="KPX_LOG_LEVEL"):
        load_config()


def test_each_day_has_its_own_file_and_expired_ones_are_deleted(config):
    today = dt.date.today()
    expired, kept = (daily_log_file(config.log_file, today - dt.timedelta(days=days)) for days in (366, 365))
    unrelated = config.log_file.with_name("operations.log.bak")
    for path in (expired, kept, unrelated):
        path.write_text("x", encoding="utf-8")
    configure(config)
    logger.info("new")
    assert [e["op"] for e in entries(config)] == ["new"]
    assert kept.exists() and unrelated.exists() and not expired.exists()


def test_processes_share_one_file(config):
    first, second = (OperationLogHandler(config.log_file, 365) for _ in range(2))
    for handler, text in ((first, "one"), (second, "two"), (first, "three")):
        handler.emit(logging.LogRecord("kpx_mcp", logging.INFO, "", 0, text, None, None))
    assert current(config).read_text(encoding="utf-8") == "one\ntwo\nthree\n"
