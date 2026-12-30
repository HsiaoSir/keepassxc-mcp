import pyotp
from pykeepass import PyKeePass
from pykeepass.entry import Entry

from kpx_mcp.entries.fields import STD_FIELDS
from kpx_mcp.entries.passwords import generate_password
from kpx_mcp.entries.references import find_group
from kpx_mcp.errors import KpxError


def apply_edits(kp: PyKeePass, e: Entry, *, title=None, username=None, password=None, url=None,
           notes=None, tags=None, add_tags=None, remove_tags=None, attributes=None,
           protected=None, delete_attributes=None, otp=None, generate=None,
           move_to=None) -> list[str]:
    changed = []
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
    prot = set(protected or [])
    for k, v in (attributes or {}).items():
        if k in STD_FIELDS or k == "otp":
            raise KpxError(f"'{k}' is a standard field, not a custom attribute")
        if (k in e.custom_properties and e.get_custom_property(k) == str(v)
                and e.is_custom_property_protected(k) == (k in prot)):
            continue
        e.set_custom_property(k, str(v), protect=k in prot)
        changed.append(f"attr:{k}")
    for k in delete_attributes or []:
        if k in e.custom_properties:
            e.delete_custom_property(k)
            changed.append(f"attr:{k}(deleted)")
    if move_to is not None:
        kp.move_entry(e, find_group(kp, move_to, create=True))
        changed.append("group")
    return changed
