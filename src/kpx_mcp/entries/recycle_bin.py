from collections.abc import Iterable, Iterator

from pykeepass import PyKeePass
from pykeepass.entry import Entry
from pykeepass.group import Group

from kpx_mcp.entries.references import group_path
from kpx_mcp.entries.scope import in_scope


def recycle_bin(kp: PyKeePass) -> Group | None:
    identifier = kp.tree.find("Meta/RecycleBinUUID")
    if identifier is None or not identifier.text:
        return None
    return kp.recyclebin_group


def in_group(e: Entry, g: Group) -> bool:
    p = e.group
    while p is not None:
        if p.uuid == g.uuid:
            return True
        p = p.parentgroup
    return False


def visible_entries(kp: PyKeePass, entries: Iterable[Entry]) -> Iterator[Entry]:
    discarded = recycle_bin(kp)
    visible: dict[object, bool] = {}
    for e in entries:
        parent = e._element.getparent()
        if parent not in visible:
            visible[parent] = in_scope(group_path(e.group)) and (discarded is None or not in_group(e, discarded))
        if visible[parent]:
            yield e
