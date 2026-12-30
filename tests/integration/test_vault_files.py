import os
import shutil
import subprocess

import pytest
from support import SECRET, mode

from kpx_mcp.editing.entries import add_entry
from kpx_mcp.storage.vault import init_vault


def test_init_files_and_modes(vault_env, monkeypatch):
    monkeypatch.setenv("KPX_DB", str(vault_env / "new" / "test.kdbx"))
    monkeypatch.setenv("KPX_KEYFILE", str(vault_env / "new-key" / "test.key"))
    assert len(init_vault()["created"]) == 2
    assert mode(vault_env / "new" / "test.kdbx") == 0o600
    assert mode(vault_env / "new-key" / "test.key") == 0o400
    assert init_vault()["created"] == []


def test_keepassxc_cli_reads_our_writes(vault_env):
    if not shutil.which("keepassxc-cli"):
        pytest.skip("keepassxc-cli not installed")
    add_entry("Interop/one", username="u", password=SECRET, attributes={"k": "v"})
    r = subprocess.run(["keepassxc-cli", "show", "-q", "--no-password",
                        "-k", os.environ["KPX_KEYFILE"], "-s",
                        os.environ["KPX_DB"], "Interop/one"],
                       check=False, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stderr
    assert SECRET in r.stdout and "u" in r.stdout
