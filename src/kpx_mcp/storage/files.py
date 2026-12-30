import os
import tempfile
from pathlib import Path

from kpx_mcp.errors import KpxError

PRIVATE_MODE = "inherited" if os.name == "nt" else "600"


def make_private_directory(path: Path) -> None:
    if not path.is_dir():
        path.mkdir(mode=0o700, parents=True, exist_ok=True)


def write_private(dest: Path, data: bytes, overwrite: bool) -> None:
    dest = dest.expanduser()
    if dest.exists() and not overwrite:
        raise KpxError(f"{dest} exists (pass overwrite)")
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=f".{dest.name}.")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, dest)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
