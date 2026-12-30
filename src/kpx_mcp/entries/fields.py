import uuid

from pykeepass.entry import Entry

from kpx_mcp.entries.otp import totp_code
from kpx_mcp.entries.references import REF_FIELD, REF_RE, entry_path
from kpx_mcp.errors import KpxError

STD_FIELDS = ("title", "username", "password", "url", "notes")
BROKEN_REFERENCE = "BROKEN"


MAX_REFERENCE_DEPTH = 5


def _resolve(e: Entry, field: str) -> tuple[Entry, str]:
    for _ in range(MAX_REFERENCE_DEPTH + 1):
        m = REF_RE.match(getattr(e, field) or "")
        if not m:
            return e, field
        target = e._kp.find_entries(uuid=uuid.UUID(m.group(2)), first=True)
        if target is None:
            raise KpxError(f"broken reference in {entry_path(e)}.{field}")
        e, field = target, REF_FIELD[m.group(1)]
    raise KpxError(f"reference loop at {entry_path(e)}")


def deref_field(e: Entry, field: str) -> str:
    owner, name = _resolve(e, field)
    return getattr(owner, name) or ""


def public_username(e: Entry) -> str:
    try:
        owner, name = _resolve(e, "username")
    except KpxError:
        return e.username or ""
    return e.username if name == "password" else getattr(owner, name) or ""


def field_references(e: Entry) -> dict:
    out = {}
    for f in ("username", "password"):
        m = REF_RE.match(getattr(e, f) or "")
        if m:
            tgt = e._kp.find_entries(uuid=uuid.UUID(m.group(2)), first=True)
            out[f] = entry_path(tgt) if tgt else BROKEN_REFERENCE
    return out


def attribute_names(e: Entry) -> list[str]:
    return sorted(k for k in e.custom_properties.keys() if k != "otp")


def safe_deref(e: Entry, field: str) -> str:
    try:
        return deref_field(e, field)
    except KpxError:
        return getattr(e, field) or ""


def public_attribute_values(e: Entry) -> list[str]:
    return [e.get_custom_property(k) or "" for k in attribute_names(e)
            if not e.is_custom_property_protected(k)]


def read_field(e: Entry, field: str | None) -> str:
    f = (field or "password").strip()
    if f.lower() in STD_FIELDS:
        v = deref_field(e, f.lower())
    elif f.lower() == "otp":
        v = e.otp
    elif f.lower() == "totp":
        v = totp_code(e)["code"]
    else:
        if f not in e.custom_properties:
            raise KpxError(f"field not found on {entry_path(e)}: {f}")
        v = e.get_custom_property(f)
    return v or ""
