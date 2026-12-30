import json
import os

import pytest
from support import posix_only

from kpx_mcp import cli


def run_doctor(capsys, code=0):
    if code:
        with pytest.raises(SystemExit, match=str(code)):
            cli.main(["doctor"])
    else:
        assert cli.main(["doctor"]) == 0
    report = json.loads(capsys.readouterr().out)
    return report, {check["check"]: check for check in report["checks"]}


def test_healthy_vault(vault_env, capsys, monkeypatch):
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/agent")
    report, checks = run_doctor(capsys)
    assert report["ok"] and checks["vault"]["detail"].startswith("KDBX 4.0")
    assert checks["mcp_access"]["detail"] == "read-only, values hidden, groups: all"
    assert checks["password"]["detail"] == "not set"


@posix_only
def test_problems_are_reported_without_creating_a_vault(vault_env, capsys, monkeypatch):
    os.chmod(os.environ["KPX_KEYFILE"], 0o644)
    monkeypatch.setenv("KPX_DB", str(vault_env / "missing.kdbx"))
    report, checks = run_doctor(capsys, code=1)
    assert not report["ok"] and not checks["database"]["ok"] and not checks["vault"]["ok"]
    assert "readable by others" in checks["keyfile"]["detail"]
    assert not (vault_env / "missing.kdbx").exists()
