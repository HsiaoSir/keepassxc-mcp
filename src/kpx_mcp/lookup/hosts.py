import ipaddress
import re
from collections import Counter

from pykeepass.entry import Entry

from kpx_mcp.config import load_config
from kpx_mcp.entries.attributes import public_attributes
from kpx_mcp.entries.fields import field_references, public_username
from kpx_mcp.entries.recycle_bin import visible_entries
from kpx_mcp.entries.references import entry_path, entry_ref, group_path
from kpx_mcp.errors import KpxError
from kpx_mcp.storage.vault import vault

_TOKEN_SPLIT = re.compile(r"[\s,;/|()（）、]+")
_ADDRESS = re.compile(r"(?:[a-z][a-z0-9+.-]*://)?(?:[^@/\s]*@)?(\[[^\]]+\]|[^/:?#\s{}]+)"
                      r"(?::\d+)?(?:[/?#].*)?", re.S)
NOTHING_FOUND = "no host matches; try kp_search (kpx search), which looks at every field"


def _url_host(url: str | None) -> str | None:
    text = (url or "").strip().lower()
    if _is_ip_address(text):
        return text
    m = _ADDRESS.fullmatch(text)
    return m[1] if m else None


def _is_ip_address(text: str) -> bool:
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return True


def is_skipped(path: str, skipped: tuple[str, ...]) -> str | None:
    return next((group for group in skipped if path == group or path.startswith(f"{group}/")), None)


def _host_tokens(e: Entry) -> set[str]:
    toks = set()
    if e.group is not None and e.group.name:
        toks.add(e.group.name.lower())
    h = _url_host(e.url)
    if h:
        toks.add(h)
    public = public_attributes(e)
    for k in ("HOSTS", "SSH_ALIAS", "ALIASES", "HOSTNAME"):
        if v := public.get(k):
            toks |= {x.lower() for x in _TOKEN_SPLIT.split(v) if x}
    return toks


def host(query: str, site: str | None = None) -> dict:
    q = query.strip().lower()
    if not q:
        raise KpxError("give a host name, IP or alias")
    skipped = load_config().host_skip_groups
    with vault() as kp:
        exact, partial = [], []
        hidden: Counter[str] = Counter()
        for e in visible_entries(kp, kp.entries):
            path = entry_path(e)
            top = path.split("/", 1)[0]
            if site and top.lower() != site.lower():
                continue
            toks = _host_tokens(e)
            if group := is_skipped(path, skipped):
                hidden[group] += any(q in tk for tk in toks)
                continue
            if q in toks:
                exact.append(e)
            elif any(q in tk for tk in toks):
                partial.append(e)
        hits = exact or partial
        groups: dict[str, dict] = {}
        for e in hits:
            gp = group_path(e.group)
            g = groups.setdefault(gp, {"host": gp, "site": gp.split("/", 1)[0],
                                       "addresses": set(), "attributes": {}, "logins": []})
            h = _url_host(e.url)
            if h:
                g["addresses"].add(h)
            for k, v in public_attributes(e).items():
                g["attributes"].setdefault(k, v)
            g["logins"].append({"path": entry_path(e), "ref": entry_ref(e), "title": e.title,
                                "username": public_username(e), "url": e.url,
                                **({"credential": r} if (r := field_references(e)) else {}),
                                "tags": [x for x in e.tags if x]})
        out = []
        for g in groups.values():
            g["addresses"] = sorted(g["addresses"])
            out.append(g)
    sites = sorted({g["site"] for g in out})
    return {"query": query, "match": "exact" if exact else ("partial" if partial else "none"),
            "count": len(out), "ambiguous": len(sites) > 1, "sites": sites, "hosts": out[:20],
            **({} if out else _nothing_found({group: n for group, n in hidden.items() if n}))}


def _nothing_found(skipped: dict[str, int]) -> dict:
    if not skipped:
        return {"hint": NOTHING_FOUND}
    return {"skipped_groups": skipped,
            "hint": f"{NOTHING_FOUND}. The groups in skipped_groups have matches, but KPX_HOST_SKIP_GROUPS "
                    "or the settings file leaves them out here"}
