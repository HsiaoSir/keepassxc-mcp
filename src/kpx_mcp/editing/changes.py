from collections.abc import Callable

import pyotp
from pykeepass import PyKeePass
from pykeepass.entry import Entry
from pykeepass.group import Group

from kpx_mcp.entries.attributes import (
    OTP,
    attributes,
    delete_attribute,
    protected_names,
    public_attributes,
    set_attribute,
)
from kpx_mcp.entries.fields import STD_FIELDS, reject_hidden_references
from kpx_mcp.entries.passwords import generate_password
from kpx_mcp.entries.references import find_group
from kpx_mcp.entries.secret_names import is_secret_name
from kpx_mcp.errors import KpxError


def edit_with_history(e: Entry, edit: Callable[[], list[str]]) -> list[str]:
    e.save_history()
    changed = edit()
    if changed:
        e.touch(modify=True)
        return changed
    e.delete_history(e.history[-1])
    if not e.history:
        e.delete_history(all=True)
    return changed


def apply_edits(kp: PyKeePass, e: Entry, *, title: str | None = None, username: str | None = None,
                password: str | None = None, url: str | None = None, notes: str | None = None,
                tags: str | list[str] | None = None, add_tags: str | list[str] | None = None,
                remove_tags: str | list[str] | None = None, attributes: dict[str, str] | None = None,
                protected: list[str] | None = None, unprotected: list[str] | None = None,
                delete_attributes: list[str] | None = None, otp: str | None = None, generate: int | None = None,
                move_to: str | None = None) -> list[str]:
    changed = []
    for value in (title, username, password, url, notes, otp, *(attributes or {}).values()):
        reject_hidden_references(e, str(value or ""))
    if generate:
        password = generate_password(int(generate))
    for name, val in (("title", title), ("username", username), ("password", password),
                      ("url", url), ("notes", notes)):
        if val is not None and (getattr(e, name) or "") != val:
            setattr(e, name, val)
            changed.append(name)
    if otp and not otp.startswith("otpauth://"):
        otp = pyotp.TOTP(otp.replace(" ", "")).provisioning_uri(e.title or "entry", issuer_name="kpx")
    if otp is not None and otp != (e.otp or ""):
        e.otp = otp
        changed.append("otp")
    changed += _edit_tags(e, tags, add_tags, remove_tags)
    changed += _edit_attributes(e, attributes or {}, protected or [], unprotected or [], delete_attributes or [])
    if move_to is not None:
        target = find_group(kp, move_to, create=True)
        if target.uuid != e.group.uuid:
            kp.move_entry(e, target)
            changed.append("group")
    return changed


def tag_list(tags: str | list[str] | None) -> list[str]:
    wanted = [tags] if isinstance(tags, str) else [] if tags is None else tags
    if not isinstance(wanted, list) or not all(isinstance(t, str) for t in wanted):
        raise KpxError("tags must be a list of strings, or one string for a single tag")
    if any(separator in t for t in wanted for separator in ",;"):
        raise KpxError("a tag cannot contain a comma or semicolon; give several tags as a list")
    return list(dict.fromkeys(t for t in wanted if t))


def _edit_tags(e: Entry, tags: str | list[str] | None, added: str | list[str] | None,
               removed: str | list[str] | None) -> list[str]:
    current = [t for t in e.tags if t]
    kept = tag_list(tags) if tags is not None else current
    unwanted = tag_list(removed)
    new = [t for t in dict.fromkeys([*kept, *tag_list(added)]) if t not in unwanted]
    if set(new) == set(current):
        return []
    e.tags = new
    return ["tags"]


def _edit_attributes(e: Entry, wanted: dict[str, str], protected: list[str], unprotected: list[str],
                     deleted: list[str]) -> list[str]:
    changed = []
    present, hidden = attributes(e), protected_names(e)
    protections = _requested_protections(present, wanted, protected, unprotected)
    for k, v in ({k: present[k] for k in protections if k in present} | wanted).items():
        if k.lower() in STD_FIELDS or k == OTP:
            raise KpxError(f"'{k}' is a standard field, not a custom attribute")
        protect = protections.get(k, k in hidden)
        if present.get(k) == str(v) and (k in hidden) == protect:
            continue
        set_attribute(e, k, str(v), protect)
        changed.append(f"attr:{k}")
    present = attributes(e)
    for k in deleted:
        if k in present:
            delete_attribute(e, k)
            changed.append(f"attr:{k}(deleted)")
    return changed


def _requested_protections(present: dict, wanted: dict, protected: list[str],
                           unprotected: list[str]) -> dict[str, bool]:
    if both := set(protected) & set(unprotected):
        raise KpxError(f"both protected and unprotected: {', '.join(sorted(both))}")
    requested = {k: True for k in protected} | {k: False for k in unprotected}
    for k in requested:
        if k not in wanted and k not in present:
            raise KpxError(f"no attribute '{k}' to protect or unprotect")
    return requested


def protection_warnings(e: Entry, wanted: dict[str, str] | None, unprotected: list[str] | None = None) -> dict:
    public = public_attributes(e) if wanted else {}
    exposed = [k for k in wanted or {} if k in public and k not in (unprotected or [])
               and is_secret_name(k)]
    if not exposed:
        return {}
    return {"warnings": [f"attribute '{k}' looks like a secret but is not protected, so every search can show it; "
                         "protect it, or list it as unprotected if it is not a secret" for k in exposed]}


def new_entry(kp: PyKeePass, group: Group, title: str) -> Entry:
    e = kp.add_entry(group, "", "", "", force_creation=True)
    e.title = title
    return e
