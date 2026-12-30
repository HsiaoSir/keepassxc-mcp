from collections.abc import Iterable, Iterator

from pykeepass import PyKeePass
from pykeepass.entry import Entry
from pykeepass.group import Group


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


def without_recycled(kp: PyKeePass, entries: Iterable[Entry]) -> Iterator[Entry]:
    discarded = recycle_bin(kp)
    return (e for e in entries if discarded is None or not in_group(e, discarded))
