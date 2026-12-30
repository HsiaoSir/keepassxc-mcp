import hashlib

from pykeepass import PyKeePass

from kpx_mcp.entries.attributes import attributes
from kpx_mcp.entries.recycle_bin import visible_entries
from kpx_mcp.entries.references import REF_RE, entry_path
from kpx_mcp.integrations.ssh_agent.keeagent import KEEAGENT


def digest(v: str | bytes) -> str:
    b = v.encode() if isinstance(v, str) else v
    return hashlib.sha256(b.strip()).hexdigest()


def value_index(kp: PyKeePass) -> dict[str, list[str]]:
    idx: dict[str, list[str]] = {}

    def put(v, where):
        if v and len(v.strip() if isinstance(v, (str, bytes)) else v) >= 4:
            lst = idx.setdefault(digest(v), [])
            if where not in lst:
                lst.append(where)

    for e in visible_entries(kp, kp.entries):
        p = entry_path(e)
        if not REF_RE.match(e.password or ""):
            put(e.password, f"{p}#password")
        for k, v in attributes(e).items():
            put(v, f"{p}#{k}")
        for a in e.attachments:
            if a.filename != KEEAGENT:
                put(a.binary, f"{p}[{a.filename}]")
    return idx
