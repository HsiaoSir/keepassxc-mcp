import datetime as dt
import os
import stat
from pathlib import Path

import pytest
from keyring.backend import KeyringBackend
from keyring.errors import PasswordDeleteError

from kpx_mcp.log import daily_log_file

SECRET = "S3cret-Value-Do-Not-Log"
posix_only = pytest.mark.skipif(os.name == "nt", reason="needs POSIX")


class MemoryKeyring(KeyringBackend):
    priority = 1

    def __init__(self) -> None:
        super().__init__()
        self.passwords = {}

    def get_password(self, service, username):
        return self.passwords.get((service, username))

    def set_password(self, service, username, password):
        self.passwords[service, username] = password

    def delete_password(self, service, username):
        if self.passwords.pop((service, username), None) is None:
            raise PasswordDeleteError


def log_text(tmp_path: Path) -> str:
    return daily_log_file(tmp_path / "state" / "operations.log", dt.date.today()).read_text(encoding="utf-8")


def is_private(p) -> bool:
    return os.name == "nt" or not stat.S_IMODE(os.stat(p).st_mode) & 0o077
