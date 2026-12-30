import logging
import os
import re
import subprocess
import tempfile
import time
from contextlib import nullcontext
from pathlib import Path

from kpx_mcp.entries.fields import read_field
from kpx_mcp.entries.references import entry_path, find_entry, is_reference, parse_ref
from kpx_mcp.errors import KpxError
from kpx_mcp.integrations.process import child_environment
from kpx_mcp.log import details, elapsed_ms
from kpx_mcp.storage.vault import vault

logger = logging.getLogger(__name__)
_ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_ASKPASS_SCRIPT = '#!/bin/sh\nprintf \'%s\\n\' "$KPX_ASKPASS_VALUE"\n'


def run_with_secrets(command: list[str], env: dict[str, str] | None = None,
                     askpass: str | None = None) -> int:
    if not command:
        raise KpxError("no command given")
    if askpass and os.name == "nt":
        raise KpxError("--askpass is not supported on Windows")
    env = env or {}
    for position, (name, ref) in enumerate(env.items(), 1):
        if not _ENV_NAME_RE.fullmatch(name):
            raise KpxError(f"--env {position}: the part before = is not a valid variable name")
        if not is_reference(ref):
            raise KpxError(f"--env {position}: the value must be a kp:// or uuid: reference")
    if askpass and not is_reference(askpass):
        raise KpxError("--askpass must be a kp:// or uuid: reference")
    wanted = dict(env)
    if askpass:
        wanted["KPX_ASKPASS_VALUE"] = askpass
    values: dict[str, str] = {}
    paths: dict[str, str] = {}
    with vault() as kp:
        for name, ref in wanted.items():
            loc, field = parse_ref(ref)
            e = find_entry(kp, loc)
            values[name] = read_field(e, field or "password")
            paths[name] = f"{entry_path(e)}#{field or 'password'}"
    logger.info("run", extra=details(target=Path(command[0]).name, refs=paths))
    child = child_environment(**values)
    with tempfile.TemporaryDirectory(prefix="kpx-askpass-") if askpass else nullcontext() as directory:
        if directory:
            helper = Path(directory) / "askpass"
            helper.write_text(_ASKPASS_SCRIPT, encoding="utf-8")
            helper.chmod(0o700)
            child.update(SSH_ASKPASS=str(helper), SSH_ASKPASS_REQUIRE="force",
                         SUDO_ASKPASS=str(helper))
            child.setdefault("DISPLAY", ":0")
        started = time.perf_counter()
        try:
            code = subprocess.run(command, env=child, check=False).returncode
        except FileNotFoundError:
            raise KpxError(f"command not found: {command[0]}") from None
    logger.info("run_finished", extra=details(target=Path(command[0]).name, exit_code=code,
                                              duration_ms=elapsed_ms(started)))
    return code
