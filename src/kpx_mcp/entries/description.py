from pykeepass.entry import Entry

from kpx_mcp.entries.fields import attribute_names, field_references, public_username, safe_deref
from kpx_mcp.entries.otp import LEGACY_SEED
from kpx_mcp.entries.references import entry_path, entry_ref, group_path


def summary(e: Entry) -> dict:
    return {
        "path": entry_path(e),
        "ref": entry_ref(e),
        "uuid": e.uuid.hex,
        "title": e.title,
        "username": public_username(e),
        "url": e.url,
        "tags": [t for t in e.tags if t],
        "attributes": attribute_names(e),
        "attachments": [a.filename for a in e.attachments],
        "has_password": bool(e.password),
        "has_totp": bool(e.otp or e.custom_properties.get(LEGACY_SEED)),
        **({"refs": r} if (r := field_references(e)) else {}),
        **({"expires": e.expiry_time.date().isoformat()} if e.expires and e.expiry_time else {}),
    }


def entry_detail(e: Entry, reveal: bool = False) -> dict:
    d = summary(e)
    d["notes"] = e.notes
    attrs = {}
    for k in attribute_names(e):
        v = e.get_custom_property(k)
        if e.is_custom_property_protected(k) and not reveal:
            v = "********"
        attrs[k] = v
    d["attributes"] = attrs
    d["attachments"] = [{"name": a.filename, "size": len(a.data or b"")} for a in e.attachments]
    d["password"] = safe_deref(e, "password") if reveal else ("********" if e.password else "")
    if reveal and e.otp:
        d["otp"] = e.otp
    d["expires"] = e.expires
    d["expiry_time"] = e.expiry_time.isoformat() if e.expires and e.expiry_time else None
    d["mtime"] = e.mtime.isoformat() if e.mtime else None
    d["group"] = group_path(e.group)
    return d


def revealed_fields(e: Entry) -> list[str]:
    protected = [k for k in attribute_names(e) if e.is_custom_property_protected(k)]
    return [*(["password"] if e.password else []), *protected, *(["otp"] if e.otp else [])]
