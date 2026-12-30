import logging
import os
import subprocess
import tempfile
import time
from pathlib import Path

from kpx_mcp.errors import KpxError
from kpx_mcp.integrations.process import child_environment
from kpx_mcp.log import details, elapsed_ms

logger = logging.getLogger(__name__)
SSH_ADD_TIMEOUT_SECONDS = 30
_ASKPASS_SCRIPT = '#!/bin/sh\nprintf "%s\\n" "$KPX_SSH_PASSPHRASE"\n'


def load_private_key(key: bytes, passphrase: str, lifetime: int, confirm: bool) -> str:
    if os.name == "nt":
        raise KpxError("loading SSH keys is not supported on Windows")
    if not os.environ.get("SSH_AUTH_SOCK"):
        raise KpxError("SSH_AUTH_SOCK is not set; no ssh-agent to load into")
    command = ["ssh-add", "-t", str(lifetime), *(["-c"] if confirm else []), "-"]
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as directory:
        askpass = Path(directory) / "askpass.sh"
        askpass.write_text(_ASKPASS_SCRIPT, encoding="utf-8")
        askpass.chmod(0o700)
        env = child_environment(SSH_ASKPASS=str(askpass), SSH_ASKPASS_REQUIRE="force",
                                DISPLAY=os.environ.get("DISPLAY", ":0"), KPX_SSH_PASSPHRASE=passphrase)
        try:
            result = subprocess.run(command, input=key, capture_output=True, env=env, check=False,
                                    start_new_session=True, timeout=SSH_ADD_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            raise KpxError(f"ssh-add did not finish within {SSH_ADD_TIMEOUT_SECONDS} seconds") from None
    message = result.stderr.decode(errors="replace").strip()
    logger.debug("ssh_add_finished", extra=details(exit_code=result.returncode, duration_ms=elapsed_ms(started)))
    if result.returncode != 0:
        raise KpxError(f"ssh-add failed: {message}")
    return message
