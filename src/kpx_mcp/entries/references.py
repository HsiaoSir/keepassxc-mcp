import re
import uuid

from pykeepass import PyKeePass
from pykeepass.entry import Entry
from pykeepass.group import Group

from kpx_mcp.entries.scope import in_scope
from kpx_mcp.errors import KpxError

KP_URI_RE = re.compile(r"kp://(?:\{[^}]+\}|[^\s\"'#{]+)(?:#[A-Za-z0-9_.\-]+)?")


REF_RE = re.compile(r"^\{REF:([TUPAN])@I:([0-9A-Fa-f]{32})\}$")


REF_FIELD = {"T": "title", "U": "username", "P": "password", "A": "url", "N": "notes"}


def group_path(g: Group) -> str:
    return "/".join(p for p in (g.path or []) if p)


def entry_path(e: Entry) -> str:
    return "/".join(p for p in (e.path or []) if p is not None)


def parse_ref(ref: str) -> tuple[str, str | None]:
    ref = ref.strip()
    field = None
    if ref.startswith("kp://"):
        ref = ref[5:]
        if ref.startswith("{") and "}" in ref:
            path, rest = ref[1:].split("}", 1)
            if rest.startswith("#"):
                field = rest[1:]
            return path.strip("/"), field or None
        if "#" in ref:
            ref, field = ref.rsplit("#", 1)
    return ref.strip("/"), field


def _uuid_of(loc: str) -> uuid.UUID | None:
    s = loc[5:] if loc.startswith("uuid:") else loc
    if re.fullmatch(r"[0-9a-fA-F]{32}|[0-9a-fA-F-]{36}", s):
        return uuid.UUID(s)
    return None


def find_entry(kp: PyKeePass, ref: str) -> Entry:
    loc, _ = parse_ref(ref)
    u = _uuid_of(loc)
    if u:
        e = kp.find_entries(uuid=u, first=True)
    else:
        parts = loc.split("/")
        e = kp.find_entries(path=parts) if parts and parts[-1] else None
    if e is None or not in_scope(group_path(e.group)):
        raise KpxError(f"entry not found: {loc}")
    return e


def find_group(kp: PyKeePass, path: str, create: bool = False) -> Group:
    parts = [p for p in path.strip("/").split("/") if p]
    if not in_scope("/".join(parts)):
        raise KpxError(f"group not found: {path}")
    g = kp.root_group
    for p in parts:
        nxt = next((s for s in g.subgroups if s.name == p), None)
        if nxt is None:
            if not create:
                raise KpxError(f"group not found: {path}")
            nxt = kp.add_group(g, p)
        g = nxt
    return g
