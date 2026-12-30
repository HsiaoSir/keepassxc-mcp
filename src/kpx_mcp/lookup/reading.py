import logging

from kpx_mcp.entries.description import entry_detail, revealed_fields
from kpx_mcp.entries.fields import read_field
from kpx_mcp.entries.otp import totp_code
from kpx_mcp.entries.references import entry_path, find_entry, parse_ref
from kpx_mcp.log import details
from kpx_mcp.storage.vault import vault

logger = logging.getLogger(__name__)


def get_entry(ref: str, reveal: bool = False) -> dict:
    with vault() as kp:
        e = find_entry(kp, ref)
        detail = entry_detail(e, reveal=reveal)
        if reveal:
            logger.info("read_secret", extra=details(target=entry_path(e), uuid=e.uuid.hex, fields=revealed_fields(e)))
    return detail


def get_secret(ref: str, field: str | None = None) -> dict:
    _, uri_field = parse_ref(ref)
    with vault() as kp:
        e = find_entry(kp, ref)
        f = field or uri_field or "password"
        val = read_field(e, f)
        path = entry_path(e)
        logger.info("read_secret", extra=details(target=path, uuid=e.uuid.hex, field=f))
    return {"path": path, "field": f, "value": val}


def totp(ref: str) -> dict:
    with vault() as kp:
        e = find_entry(kp, ref)
        res = totp_code(e)
    logger.info("totp", extra=details(target=res["path"]))
    return res
