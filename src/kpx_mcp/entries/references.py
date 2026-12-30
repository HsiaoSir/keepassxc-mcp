import re
import uuid
from collections.abc import Iterator

from pykeepass import PyKeePass
from pykeepass.entry import Entry
from pykeepass.group import Group

from kpx_mcp.entries.scope import in_scope
from kpx_mcp.errors import KpxError

_LOCATION = r"kp://(?:\{[^}\n]+\}|[^\s\"'#{]+)"
_FIELD = r"#(?:\{[^}\n]+\}|[\w.\-]+)"
KP_URI_RE = re.compile(rf"{_LOCATION}(?:{_FIELD})?")
_KP_TEXT_RE = re.compile(rf"{_LOCATION}(?:{_FIELD}|(?P<bad_field>#))?|(?P<bad_location>kp://\{{)")
UNREADABLE = ("cannot read the reference; write kp://{Group/Title}#FIELD, with #{Field name} for a name that has "
               "spaces or signs, and use the ref from a search if the title contains }")


REF_RE = re.compile(r"^\{REF:([TUPAN])@I:([0-9A-Fa-f]{32})\}$")


REF_FIELD = {"T": "title", "U": "username", "P": "password", "A": "url", "N": "notes"}


def group_path(g: Group) -> str:
    return "/".join(p for p in (g.path or []) if p)


def entry_path(e: Entry) -> str:
    return "/".join(p for p in (e.path or []) if p is not None)


def entry_ref(e: Entry) -> str:
    return f"kp://{{uuid:{e.uuid.hex}}}"


def find_uris(text: str) -> Iterator[re.Match]:
    return _KP_TEXT_RE.finditer(text)


def is_readable(uri: re.Match) -> bool:
    return uri["bad_field"] is None and uri["bad_location"] is None


def parse_ref(ref: str) -> tuple[str, str | None]:
    ref = ref.strip()
    if ref.startswith("uuid:"):
        location, mark, field = ref.partition("#")
        return location, _field_name(field) if mark else None
    if not ref.startswith("kp://"):
        return ref.strip("/"), None
    ref = ref[5:]
    if ref.startswith("{"):
        location, closed, rest = ref[1:].partition("}")
        if not closed or rest and not rest.startswith("#"):
            raise KpxError(UNREADABLE)
        return location.strip("/"), _field_name(rest[1:]) if rest else None
    location, mark, field = _split_unbraced(ref)
    return location.strip("/"), _field_name(field) if mark else None


def _split_unbraced(ref: str) -> tuple[str, str, str]:
    if ref.endswith("}") and "#{" in ref:
        location, _, field = ref.rpartition("#{")
        return location, "#", "{" + field
    location, mark, field = ref.rpartition("#")
    return (location, mark, field) if mark else (ref, "", "")


def _field_name(text: str) -> str:
    if text.startswith("{") != text.endswith("}"):
        raise KpxError(UNREADABLE)
    name = text[1:-1] if text.startswith("{") else text
    if not name.strip():
        raise KpxError(UNREADABLE)
    return name


def is_reference(text: str) -> bool:
    if not text.startswith(("kp://", "uuid:")):
        return False
    try:
        location, _ = parse_ref(text)
    except KpxError:
        return False
    return bool(location) and (not location.startswith("uuid:") or _uuid_of(location) is not None)


def _uuid_of(loc: str) -> uuid.UUID | None:
    s = loc[5:] if loc.startswith("uuid:") else loc
    if re.fullmatch(r"[0-9a-fA-F]{32}|[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", s):
        return uuid.UUID(s)
    return None


def find_entry(kp: PyKeePass, ref: str) -> Entry:
    loc, _ = parse_ref(ref)
    u = _uuid_of(loc)
    found = kp.find_entries(uuid=u) if u else []
    if not found and not loc.startswith("uuid:"):
        found = _entries_at(kp, loc)
    return _only([e for e in found if in_scope(group_path(e.group))], "entry", "entries", loc)


def existing_entry(kp: PyKeePass, group: Group, path: str) -> Entry | None:
    title = path.rpartition("/")[2]
    found = _entries_at(kp, path) or [e for e in group.entries if e.title == title]
    return _only(found, "entry", "entries", path) if found else None


def _entries_at(kp: PyKeePass, path: str) -> list[Entry]:
    return [e for group, title in _descend(kp.root_group, path) if title
            for e in group.entries if e.title == title]


def find_group(kp: PyKeePass, path: str, create: bool = False) -> Group:
    if path.startswith("uuid:"):
        u = _uuid_of(path)
        found = kp.find_groups(uuid=u) if u else []
        return _only([g for g in found if in_scope(group_path(g))], "group", "groups", path)
    parts = [p for p in path.strip("/").split("/") if p]
    if not in_scope("/".join(parts)):
        raise KpxError(f"group not found: {path}")
    for length in range(len(parts), -1 if create else len(parts) - 1, -1):
        groups = [g for g, rest in _descend(kp.root_group, "/".join(parts[:length])) if not rest]
        if len(groups) > 1 and not in_scope(group_path(groups[0])):
            break
        if groups:
            g = _only(groups, "group", "groups", path)
            for name in parts[length:]:
                g = kp.add_group(g, name)
            return g
    raise KpxError(f"group not found: {path}")


def _descend(group: Group, path: str) -> Iterator[tuple[Group, str]]:
    yield group, path
    for child in group.subgroups:
        name = child.name or ""
        if not name:
            yield from (found for found in _descend(child, path) if found[1])
        elif path == name:
            yield child, ""
        elif path.startswith(f"{name}/"):
            yield from _descend(child, path[len(name) + 1:])


def _only[T: (Entry, Group)](found: list[T], one: str, many: str, loc: str) -> T:
    if not found:
        raise KpxError(f"{one} not found: {loc}")
    if len(found) > 1:
        identifiers = ", ".join(f"uuid:{item.uuid.hex}" for item in found)
        raise KpxError(f"{len(found)} {many} match {loc}; use one of {identifiers}")
    return found[0]
