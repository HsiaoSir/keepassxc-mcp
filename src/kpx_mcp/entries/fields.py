import re
import uuid

from pykeepass.entry import Entry

from kpx_mcp.entries.otp import totp_code
from kpx_mcp.entries.references import REF_FIELD, REF_RE, entry_path, group_path
from kpx_mcp.entries.scope import in_scope, is_limited
from kpx_mcp.errors import KpxError

STD_FIELDS = ("title", "username", "password", "url", "notes")
BROKEN_REFERENCE = "BROKEN"
HIDDEN_REFERENCE = "BROKEN or outside the allowed groups"


MAX_REFERENCE_DEPTH = 5


_ANY_REFERENCE = re.compile(r"\{REF:", re.I)
_REFERENCE_BY_ID = re.compile(r"\{REF:[TUPAN]@I:([0-9A-F]{32})\}", re.I)


def reject_hidden_references(e: Entry, value: str) -> None:
    if not is_limited():
        return
    for start in _ANY_REFERENCE.finditer(value):
        reference = _REFERENCE_BY_ID.match(value, start.start())
        if reference is None or _reference_target(e, reference[1]) is None:
            raise KpxError("a {REF:...} reference may only name, by its identifier, an entry inside the allowed groups")


def _reference_target(e: Entry, identifier: str) -> Entry | None:
    target = e._kp.find_entries(uuid=uuid.UUID(identifier), first=True)
    return target if target is not None and in_scope(group_path(target.group)) else None


def _resolve(e: Entry, field: str) -> tuple[Entry, str]:
    for _ in range(MAX_REFERENCE_DEPTH + 1):
        m = REF_RE.match(getattr(e, field) or "")
        if not m:
            return e, field
        target = _reference_target(e, m.group(2))
        if target is None:
            raise KpxError(f"broken reference in {entry_path(e)}.{field}"
                           + (", or its target is outside the allowed groups" if is_limited() else ""))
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
            tgt = _reference_target(e, m.group(2))
            out[f] = entry_path(tgt) if tgt else HIDDEN_REFERENCE if is_limited() else BROKEN_REFERENCE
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
