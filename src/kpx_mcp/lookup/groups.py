from collections import Counter
from collections.abc import Iterator

from pykeepass.group import Group

from kpx_mcp.entries.recycle_bin import recycle_bin
from kpx_mcp.entries.references import find_group, group_path
from kpx_mcp.entries.scope import in_scope
from kpx_mcp.storage.vault import vault


def groups(parent: str | None = None, limit: int = 200) -> dict:
    with vault() as kp:
        start = find_group(kp, parent) if parent else kp.root_group
        discarded = recycle_bin(kp)
        found = sorted(((path, g) for path, g in _below(start, group_path(start), discarded) if in_scope(path)),
                       key=lambda item: item[0])
        same_path = Counter(path for path, _ in found)
        shown = [{"path": path, "entries": len(g.entries)}
                 | ({"ref": f"uuid:{g.uuid.hex}"} if same_path[path] > 1 or not path else {})
                 for path, g in found[:max(limit, 0)]]
    return {"count": len(shown), "total": len(found), "groups": shown}


def _below(group: Group, path: str, discarded: Group | None) -> Iterator[tuple[str, Group]]:
    for child in group.subgroups:
        if discarded is not None and child.uuid == discarded.uuid:
            continue
        child_path = "/".join(part for part in (path, child.name) if part)
        yield child_path, child
        yield from _below(child, child_path, discarded)
