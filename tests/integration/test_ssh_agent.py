import os
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path

import pytest
from support import log_text, posix_only

from kpx_mcp.editing.attachments import attachment_import
from kpx_mcp.editing.entries import add_entry
from kpx_mcp.injection.ssh_key import ssh_add


@posix_only
@pytest.mark.skipif(not shutil.which("ssh-agent") or not shutil.which("ssh-keygen"),
                    reason="needs OpenSSH")
def test_ssh_add_encrypted_key(vault_env, tmp_path, monkeypatch):
    kdir = tmp_path / "ssh"
    kdir.mkdir()
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "pass phrase!", "-C", "kpx-test",
                    "-f", str(kdir / "id_ed25519")], check=True)
    sock = Path(tempfile.mkdtemp(dir="/tmp", prefix="kpx")) / "a.sock"
    out = subprocess.run(["ssh-agent", "-a", str(sock), "-s"], capture_output=True, text=True,
                         check=True).stdout
    pid = int(out.split("SSH_AGENT_PID=")[1].split(";")[0])
    try:
        monkeypatch.setenv("SSH_AUTH_SOCK", str(sock))
        add_entry("SSH/test", password="pass phrase!")
        attachment_import("SSH/test", str(kdir / "id_ed25519"))
        attachment_import("SSH/test", str(kdir / "id_ed25519.pub"))
        r = ssh_add("SSH/test", lifetime=60)
        assert r["source"] == "attachment:id_ed25519"
        listed = subprocess.run(["ssh-add", "-l"], check=False, capture_output=True, text=True,
                                env={**os.environ, "SSH_AUTH_SOCK": str(sock)}).stdout
        assert "kpx-test" in listed
        assert "pass phrase!" not in log_text(vault_env)
    finally:
        os.kill(pid, signal.SIGTERM)
        shutil.rmtree(sock.parent, ignore_errors=True)
