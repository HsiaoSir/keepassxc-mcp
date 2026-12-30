import binascii
import time

import pyotp
from pykeepass.entry import Entry

from kpx_mcp.entries.attributes import attributes
from kpx_mcp.entries.references import entry_path
from kpx_mcp.errors import KpxError

LEGACY_SEED, LEGACY_SETTINGS = "TOTP Seed", "TOTP Settings"


def totp_code(e: Entry) -> dict:
    generator = _generator(e)
    if not isinstance(generator, pyotp.TOTP):
        raise KpxError("only time-based OTP is supported")
    now = time.time()
    try:
        code = generator.at(now)
    except binascii.Error:
        raise KpxError(f"cannot parse TOTP on {entry_path(e)}") from None
    return {"path": entry_path(e), "code": code,
            "seconds_remaining": int(generator.interval - now % generator.interval),
            "digits": generator.digits, "period": generator.interval}


def _generator(e: Entry) -> pyotp.OTP:
    if e.otp:
        if not e.otp.startswith("otpauth://"):
            return pyotp.TOTP(e.otp.replace(" ", ""))
        try:
            return pyotp.parse_uri(e.otp)
        except ValueError:
            raise KpxError(f"cannot parse TOTP on {entry_path(e)}") from None
    seed = attributes(e).get(LEGACY_SEED)
    if not seed:
        raise KpxError(f"no TOTP on {entry_path(e)}")
    period, digits = _legacy_settings(e)
    return pyotp.TOTP(seed.replace(" ", ""), digits=digits, interval=period)


def _legacy_settings(e: Entry) -> tuple[int, int]:
    settings = attributes(e).get(LEGACY_SETTINGS) or "30;6"
    period, _, digits = settings.partition(";")
    if not (period.isdecimal() and digits.isdecimal() and int(period) > 0 and 6 <= int(digits) <= 10):
        raise KpxError(f"unsupported TOTP Settings on {entry_path(e)}")
    return int(period), int(digits)
