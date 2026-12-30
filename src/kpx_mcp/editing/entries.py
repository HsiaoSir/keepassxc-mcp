import logging
from functools import partial
from typing import Any

from pykeepass.exceptions import UnableToSendToRecycleBin

from kpx_mcp.config import load_config
from kpx_mcp.editing.changes import apply_edits, edit_with_history, new_entry, protection_warnings
from kpx_mcp.entries.description import summary
from kpx_mcp.entries.references import entry_path, existing_entry, find_entry, find_group, group_path, parse_ref
from kpx_mcp.errors import KpxError
from kpx_mcp.log import details
from kpx_mcp.storage.vault import backup, vault

logger = logging.getLogger(__name__)


def add_entry(path: str, username: str = "", password: str | None = None, url: str | None = None,
              notes: str | None = None, tags: str | list[str] | None = None,
              attributes: dict[str, str] | None = None, protected: list[str] | None = None,
              otp: str | None = None, generate: int | None = None) -> dict:
    loc, _ = parse_ref(path)
    if "/" in loc:
        gpath, title = loc.rsplit("/", 1)
    else:
        gpath, title = "", loc
    if not title:
        raise KpxError("entry path needs a title")
    if password is None and not generate:
        generate = 32
    c = load_config()
    with vault(write=True, c=c) as kp:
        g = find_group(kp, gpath, create=True)
        if existing_entry(kp, g, loc):
            raise KpxError(f"entry already exists: {loc} (use kp_set to change it)")
        e = new_entry(kp, g, title)
        changed = apply_edits(kp, e, username=username, url=url, notes=notes, password=password,
                              generate=generate, tags=tags, attributes=attributes, protected=protected, otp=otp)
        result = summary(e) | protection_warnings(e, attributes)
    logger.info("add", extra=details(target=result["path"], fields=["title", *changed]))
    result["generated_password"] = bool(generate and password is None)
    return result


def set_entry(refs: str | list[str], **edits: Any) -> dict:
    if isinstance(refs, str):
        refs = [refs]
    if not refs:
        raise KpxError("no entries given")
    c = load_config()
    results = []
    with vault(write=True, c=c) as kp:
        targets = [find_entry(kp, r) for r in refs]
        for e in targets:
            changed = edit_with_history(e, partial(apply_edits, kp, e, **edits))
            results.append({"path": entry_path(e), "changed": changed,
                            **protection_warnings(e, edits.get("attributes"), edits.get("unprotected"))})
        bpath = backup(c, "bulk-set") if len(refs) > 1 and any(r["changed"] for r in results) else None
    for r in results:
        logger.info("set", extra=details(target=r["path"], fields=r["changed"], backup=bpath))
    return {"updated": results, "backup": bpath}


def delete(refs: str | list[str], permanent: bool = False, group: bool = False) -> dict:
    if isinstance(refs, str):
        refs = [refs]
    c = load_config()
    done = []
    with vault(write=True, c=c) as kp:
        if group:
            targets = [find_group(kp, parse_ref(r)[0]) for r in refs]
            for g in targets:
                if g.uuid == kp.root_group.uuid:
                    raise KpxError("refusing to delete the root group")
        else:
            targets = [find_entry(kp, r) for r in refs]
        for t in targets:
            name = group_path(t) if group else entry_path(t)
            if permanent:
                (kp.delete_group if group else kp.delete_entry)(t)
                how = "deleted"
            else:
                try:
                    (kp.trash_group if group else kp.trash_entry)(t)
                    how = "recycled"
                except UnableToSendToRecycleBin:
                    raise KpxError(f"{name} cannot be moved to the Recycle Bin; "
                                   "pass permanent to remove it for good") from None
            done.append({"path": name, "result": how})
        bpath = backup(c, "delete")
    for d in done:
        logger.info("delete", extra=details(target=d["path"], result=d["result"], backup=bpath))
    return {"deleted": done, "backup": bpath}
