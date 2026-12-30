import datetime as dt
import logging
from collections import Counter
from typing import Any

from pykeepass import PyKeePass
from pykeepass.entry import Entry

from kpx_mcp.config import load_config
from kpx_mcp.editing.changes import apply_edits, edit_with_history, new_entry, protection_warnings
from kpx_mcp.entries.references import existing_entry, find_entry, find_group
from kpx_mcp.errors import KpxError
from kpx_mcp.importing.plan import PlannedEntry, read_plan
from kpx_mcp.log import details
from kpx_mcp.lookup.lint import duplicate_secrets
from kpx_mcp.storage.file_access import allowed_path
from kpx_mcp.storage.vault import backup, vault

logger = logging.getLogger(__name__)


def import_spec(spec_path: str, dry_run: bool = False) -> dict:
    source = allowed_path(spec_path)
    plan = read_plan(source)
    if dry_run:
        return {"dry_run": True, "entries": [planned.outline() for planned in plan]}
    c = load_config()
    written: dict[str, Entry] = {}
    with vault(write=True, c=c) as kp:
        results = [_write_entry(kp, planned, written) for planned in sorted(plan, key=lambda p: bool(p.refs))]
        duplicates = duplicate_secrets(kp)
        bpath = backup(c, "import") if any(r["result"] != "unchanged" for r in results) else None
    logger.info("import_spec", extra=details(spec=str(source), backup=bpath, entries=results))
    return {"backup": bpath, "counts": dict(Counter(r["result"] for r in results)), "entries": results,
            **({"warning_duplicate_secrets": duplicates} if duplicates else {})}


def _write_entry(kp: PyKeePass, planned: PlannedEntry, written: dict[str, Entry]) -> dict:
    group_name, _, title = planned.path.rpartition("/")
    group = find_group(kp, group_name, create=True)
    e = existing_entry(kp, group, planned.path)
    created = e is None
    if created:
        e = new_entry(kp, group, title)
    values: dict[str, Any] = planned.fields | {
        name: _reference_target(kp, planned.path, target, written).ref(name) for name, target in planned.refs.items()}

    def write() -> list[str]:
        return [*apply_edits(kp, e, **values, tags=planned.tags, attributes=planned.attributes,
                             protected=planned.protected, unprotected=planned.unprotected),
                *_write_expiry(e, planned.expires), *_write_attachments(kp, e, planned.attachments)]

    changed = write() if created else edit_with_history(e, write)
    written[planned.path] = e
    result = "created" if created else "updated" if changed else "unchanged"
    return {"path": planned.path, "result": result, "changed": changed,
            **protection_warnings(e, planned.attributes, planned.unprotected)}


def _reference_target(kp: PyKeePass, path: str, target: str, written: dict[str, Entry]) -> Entry:
    if target in written:
        return written[target]
    try:
        return find_entry(kp, target)
    except KpxError as error:
        raise KpxError(f"{path}: reference target: {error}") from None


def _write_expiry(e: Entry, expires: str | None) -> list[str]:
    if not expires:
        return []
    when = dt.datetime.fromisoformat(expires).replace(tzinfo=dt.UTC)
    if e.expires and e.expiry_time and e.expiry_time.date() == when.date():
        return []
    e.expires, e.expiry_time = True, when
    return ["expiry"]


def _write_attachments(kp: PyKeePass, e: Entry, attachments: list[tuple[str, bytes]]) -> list[str]:
    changed = []
    for name, data in attachments:
        existing = [a for a in e.attachments if a.filename == name]
        if existing and existing[0].data == data:
            continue
        for a in existing:
            e.delete_attachment(a)
        e.add_attachment(kp.add_binary(data, protected=True), name)
        changed.append(f"attachment:{name}")
    return changed
