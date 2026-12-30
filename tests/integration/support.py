import os
import stat
from pathlib import Path

SECRET = "S3cret-Value-Do-Not-Log"


def log_text(tmp_path: Path) -> str:
    return (tmp_path / "state" / "operations.log").read_text()


def mode(p) -> int:
    return stat.S_IMODE(os.stat(p).st_mode)
