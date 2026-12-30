import datetime as dt
import hashlib

from pykeepass import PyKeePass
from pykeepass.entry import Entry

from kpx_mcp.entries.fields import BROKEN_REFERENCE, HIDDEN_REFERENCE, attribute_names, field_references
from kpx_mcp.entries.recycle_bin import visible_entries
from kpx_mcp.entries.references import REF_RE, entry_path
from kpx_mcp.lookup.hosts import NON_HOST_GROUPS
from kpx_mcp.storage.vault import vault


def lint(expiring_days: int = 30) -> dict:
    with vault() as kp:
        return lint_vault(kp, expiring_days)


def duplicate_secrets(kp: PyKeePass) -> list[list[str]]:
    paths_by_digest: dict[str, list[str]] = {}
    for e in visible_entries(kp, kp.entries):
        path = entry_path(e)
        for secret in _stored_secrets(e):
            paths = paths_by_digest.setdefault(hashlib.sha256(secret.encode()).hexdigest(), [])
            if path not in paths:
                paths.append(path)
    return [paths for paths in paths_by_digest.values() if len(paths) > 1]


def _stored_secrets(e: Entry) -> list[str]:
    values = [] if REF_RE.match(e.password or "") else [e.password]
    values += [e.get_custom_property(k) for k in attribute_names(e) if e.is_custom_property_protected(k)]
    return [v for v in values if v and len(v) >= 6]


def _expiry_state(e: Entry, now: dt.datetime, soon: dt.datetime) -> tuple[str, str] | None:
    if not (e.expires and e.expiry_time):
        return None
    expiry = e.expiry_time if e.expiry_time.tzinfo else e.expiry_time.replace(tzinfo=dt.UTC)
    if expiry >= soon:
        return None
    return "expired" if expiry < now else "expiring", expiry.date().isoformat()


def lint_vault(kp: PyKeePass, expiring_days: int) -> dict:
    now = dt.datetime.now(dt.UTC)
    soon = now + dt.timedelta(days=expiring_days)
    report: dict[str, list] = {"broken_refs": [], "duplicate_secrets": duplicate_secrets(kp),
                               "missing_notes": [], "missing_tags": [], "site_login_without_url": [],
                               "expired": [], "expiring": []}
    for e in visible_entries(kp, kp.entries):
        path = entry_path(e)
        report["broken_refs"] += [f"{path}#{field}" for field, target in field_references(e).items()
                                  if target in (BROKEN_REFERENCE, HIDDEN_REFERENCE)]
        if not (e.notes or "").strip():
            report["missing_notes"].append(path)
        if not any(e.tags):
            report["missing_tags"].append(path)
        if path.split("/", 1)[0] not in NON_HOST_GROUPS and path.count("/") >= 2 and not e.url:
            report["site_login_without_url"].append(path)
        if state := _expiry_state(e, now, soon):
            report[state[0]].append({"path": path, "on": state[1]})
    return {"counts": {k: len(v) for k, v in report.items()}, **report}
