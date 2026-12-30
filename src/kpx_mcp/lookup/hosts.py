import re

from pykeepass.entry import Entry

from kpx_mcp.entries.fields import attribute_names, field_references, public_username
from kpx_mcp.entries.recycle_bin import without_recycled
from kpx_mcp.entries.references import entry_path, group_path
from kpx_mcp.errors import KpxError
from kpx_mcp.storage.vault import vault

_TOKEN_SPLIT = re.compile(r"[\s,;/|()（）、]+")
NON_HOST_GROUPS = {"Shared", "People", "SSH Keys", "PKI", "External", "Archive"}


def _url_host(url: str | None) -> str | None:
    m = re.match(r"^[a-z][a-z0-9+.-]*://(?:[^@/]*@)?(\[[^\]]+\]|[^/:?#]+)", url or "", re.I)
    return m.group(1).lower() if m else None


def _host_tokens(e: Entry) -> set[str]:
    toks = set()
    if e.group is not None and e.group.name:
        toks.add(e.group.name.lower())
    h = _url_host(e.url)
    if h:
        toks.add(h)
    for k in ("HOSTS", "SSH_ALIAS", "ALIASES", "HOSTNAME"):
        v = e.custom_properties.get(k)
        if v and not e.is_custom_property_protected(k):
            toks |= {x.lower() for x in _TOKEN_SPLIT.split(v) if x}
    return toks


def host(query: str, site: str | None = None) -> dict:
    q = query.strip().lower()
    if not q:
        raise KpxError("give a host name, IP or alias")
    with vault() as kp:
        exact, partial = [], []
        for e in without_recycled(kp, kp.entries):
            path = entry_path(e)
            top = path.split("/", 1)[0]
            if top in NON_HOST_GROUPS:
                continue
            if site and top.lower() != site.lower():
                continue
            toks = _host_tokens(e)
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
            for k in attribute_names(e):
                if not e.is_custom_property_protected(k):
                    g["attributes"].setdefault(k, e.get_custom_property(k))
            g["logins"].append({"path": entry_path(e), "ref": f"kp://{{{entry_path(e)}}}", "title": e.title,
                                "username": public_username(e), "url": e.url,
                                **({"credential": r} if (r := field_references(e)) else {}),
                                "tags": [x for x in e.tags if x]})
        out = []
        for g in groups.values():
            g["addresses"] = sorted(g["addresses"])
            out.append(g)
    sites = sorted({g["site"] for g in out})
    return {"query": query, "match": "exact" if exact else ("partial" if partial else "none"),
            "count": len(out), "ambiguous": len(sites) > 1, "sites": sites, "hosts": out[:20]}
