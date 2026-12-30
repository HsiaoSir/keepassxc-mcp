import pyotp
from pykeepass import PyKeePass
from pykeepass.entry import Entry
from pykeepass.group import Group

from kpx_mcp.entries.fields import STD_FIELDS, reject_hidden_references
from kpx_mcp.entries.passwords import generate_password
from kpx_mcp.entries.references import find_group
from kpx_mcp.entries.secret_names import is_secret_name
from kpx_mcp.errors import KpxError


def apply_edits(kp: PyKeePass, e: Entry, *, title=None, username=None, password=None, url=None,
           notes=None, tags=None, add_tags=None, remove_tags=None, attributes=None,
           protected=None, unprotected=None, delete_attributes=None, otp=None, generate=None,
           move_to=None) -> list[str]:
    changed = []
    for value in (title, username, password, url, notes, otp, *(attributes or {}).values()):
        reject_hidden_references(e, str(value or ""))
    if generate:
        password = generate_password(int(generate))
    for name, val in (("title", title), ("username", username), ("password", password),
                      ("url", url), ("notes", notes)):
        if val is not None and getattr(e, name) != val:
            setattr(e, name, val)
            changed.append(name)
    if otp is not None and otp != e.otp:
        if otp and not otp.startswith("otpauth://"):
            otp = pyotp.TOTP(otp.replace(" ", "")).provisioning_uri(e.title or "entry", issuer_name="kpx")
        e.otp = otp
        changed.append("otp")
    cur = [t for t in e.tags if t]
    new = list(tags) if tags is not None else list(cur)
    for t in add_tags or []:
        if t not in new:
            new.append(t)
    new = [t for t in new if t not in (remove_tags or [])]
    if new != cur:
        e.tags = new
        changed.append("tags")
    protections = _requested_protections(e, attributes or {}, protected or [], unprotected or [])
    for k, v in {**{k: e.get_custom_property(k) for k in protections if k in e.custom_properties},
                 **(attributes or {})}.items():
        if k in STD_FIELDS or k == "otp":
            raise KpxError(f"'{k}' is a standard field, not a custom attribute")
        exists = k in e.custom_properties
        was_protected = exists and e.is_custom_property_protected(k)
        protect = protections.get(k, was_protected)
        if exists and e.get_custom_property(k) == str(v) and was_protected == protect:
            continue
        e.set_custom_property(k, str(v), protect=protect)
        changed.append(f"attr:{k}")
    for k in delete_attributes or []:
        if k in e.custom_properties:
            e.delete_custom_property(k)
            changed.append(f"attr:{k}(deleted)")
    if move_to is not None:
        kp.move_entry(e, find_group(kp, move_to, create=True))
        changed.append("group")
    return changed


def _requested_protections(e: Entry, attributes: dict, protected: list[str], unprotected: list[str]) -> dict[str, bool]:
    if both := set(protected) & set(unprotected):
        raise KpxError(f"both protected and unprotected: {', '.join(sorted(both))}")
    requested = {k: True for k in protected} | {k: False for k in unprotected}
    for k in requested:
        if k not in attributes and k not in e.custom_properties:
            raise KpxError(f"no attribute '{k}' to protect or unprotect")
    return requested


def protection_warnings(e: Entry, attributes: dict[str, str] | None, unprotected: list[str] | None = None) -> dict:
    exposed = [k for k in attributes or {} if k in e.custom_properties and not e.is_custom_property_protected(k)
               and k not in (unprotected or []) and is_secret_name(k)]
    if not exposed:
        return {}
    return {"warnings": [f"attribute '{k}' looks like a secret but is not protected, so every search can show it; "
                         "protect it, or list it as unprotected if it is not a secret" for k in exposed]}


def new_entry(kp: PyKeePass, group: Group, title: str) -> Entry:
    e = kp.add_entry(group, "", "", "", force_creation=True)
    e.title = title
    return e
