from pykeepass.entry import Entry

from kpx_mcp.entries.attributes import attributes, protected_names
from kpx_mcp.entries.fields import field_references, public_username, safe_deref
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
        "attributes": list(attributes(e)),
        "attachments": [a.filename for a in e.attachments],
        "has_password": bool(e.password),
        "has_totp": bool(e.otp or attributes(e).get(LEGACY_SEED)),
        **({"refs": r} if (r := field_references(e)) else {}),
        **({"expires": e.expiry_time.date().isoformat()} if e.expires and e.expiry_time else {}),
    }


def entry_detail(e: Entry, reveal: bool = False) -> dict:
    d = summary(e)
    d["notes"] = e.notes
    hidden = set() if reveal else protected_names(e)
    d["attributes"] = {name: "********" if name in hidden else value for name, value in attributes(e).items()}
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
    return [*(["password"] if e.password else []), *sorted(protected_names(e)), *(["otp"] if e.otp else [])]
