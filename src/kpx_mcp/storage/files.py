import os
import tempfile
from pathlib import Path

from kpx_mcp.errors import KpxError


def write_private(dest: Path, data: bytes, overwrite: bool) -> None:
    dest = dest.expanduser()
    if dest.exists() and not overwrite:
        raise KpxError(f"{dest} exists (pass overwrite)")
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=f".{dest.name}.")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, dest)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
