import pyotp
import pytest

from kpx_mcp.editing.entries import add_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.lookup.reading import get_secret, totp


def test_legacy_settings_are_honoured(vault_env):
    seed = pyotp.random_base32()
    add_entry("T/old", password="p" * 10, attributes={"TOTP Seed": seed, "TOTP Settings": "60;8"})
    result = totp("T/old")
    assert (result["period"], result["digits"], len(result["code"])) == (60, 8, 8)
    assert len(get_secret("kp://T/old#totp")["value"]) == 8
    add_entry("T/steam", password="p" * 10, attributes={"TOTP Seed": seed, "TOTP Settings": "30;S"})
    with pytest.raises(KpxError, match="unsupported TOTP Settings"):
        totp("T/steam")
