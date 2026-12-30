import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from kpx_mcp.entries.references import KP_URI_RE
from kpx_mcp.errors import KpxError
from kpx_mcp.importing.locators import Texts, read_text, resolve_locator, spec_file
from kpx_mcp.integrations.ssh_agent.keeagent import KEEAGENT, keeagent_settings


@dataclass
class PlannedEntry:
    path: str
    fields: dict[str, str] = field(default_factory=dict)
    refs: dict[str, str] = field(default_factory=dict)
    attributes: dict[str, str] = field(default_factory=dict)
    attachments: list[tuple[str, bytes]] = field(default_factory=list)
    protected: list[str] = field(default_factory=list)
    unprotected: list[str] = field(default_factory=list)
    tags: str | list[str] | None = None
    expires: str | None = None

    def outline(self) -> dict:
        return {"path": self.path, "fields": sorted(self.fields), "refs": self.refs,
                "attributes": sorted(self.attributes),
                "attachments": [name for name, _ in self.attachments]}


def read_plan(spec_path: Path) -> list[PlannedEntry]:
    try:
        spec = json.loads(read_text(spec_path, "utf-8"))
    except json.JSONDecodeError as error:
        raise KpxError(f"{spec_path.name} is not valid JSON: line {error.lineno} column {error.colno}") from None
    if not isinstance(spec, dict) or not isinstance(spec.get("entries", []), list):
        raise KpxError(f"{spec_path.name}: expected an object with an \"entries\" list")
    cache: Texts = {}
    return [_plan_entry(spec, entry, position, cache) for position, entry in enumerate(spec.get("entries", []), 1)]


def _plan_entry(spec: dict, entry: Any, position: int, cache: Texts) -> PlannedEntry:
    if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
        raise KpxError(f"entry {position} has no path")
    planned = PlannedEntry(path=entry["path"].strip("/"), tags=entry.get("tags"),
                           protected=_names(entry, "protected"), unprotected=_names(entry, "unprotected"),
                           expires=entry.get("expires"))
    for name in ("username", "password", "url", "notes"):
        value = entry.get(name)
        if isinstance(value, dict) and "ref" in value:
            planned.refs[name] = value["ref"]
        elif name in entry:
            planned.fields[name] = resolve_locator(spec, value, cache)
    if "otp" in entry:
        planned.fields["otp"] = resolve_locator(spec, entry["otp"], cache)
    for name, locator in (entry.get("attributes") or {}).items():
        planned.attributes[name] = resolve_locator(spec, locator, cache)
    planned.attachments = [_attachment(spec, a, cache) for a in entry.get("attachments") or []]
    _check_values(planned)
    if entry.get("ssh_agent"):
        planned.attachments.append(_agent_settings(planned, entry["ssh_agent"]))
    return planned


def _names(entry: dict, key: str) -> list[str]:
    names = entry.get(key) or []
    return [names] if isinstance(names, str) else names


def _attachment(spec: dict, attachment: dict, cache: Texts) -> tuple[str, bytes]:
    if "content" in attachment:
        if not attachment.get("name"):
            raise KpxError("an attachment with content needs a name")
        return attachment["name"], resolve_locator(spec, attachment["content"], cache).encode()
    source = spec_file(spec, attachment)
    if not source.is_file():
        raise KpxError(f"attachment file not found: {source}")
    return attachment.get("name") or source.name, source.read_bytes()


def _check_values(planned: PlannedEntry) -> None:
    values = {k: v for k, v in {**planned.fields, **planned.attributes}.items() if k != "notes"}
    for name, value in values.items():
        if KP_URI_RE.fullmatch(value.strip()):
            raise KpxError(f"{planned.path}: {name} resolves to a kp:// reference, not a value "
                           "(source already migrated to the vault?); use {\"ref\": path} instead")
    empty = [name for name, value in values.items() if not value.strip()]
    if empty:
        raise KpxError(f"{planned.path}: empty value for {', '.join(empty)}")


def _agent_settings(planned: PlannedEntry, agent: dict) -> tuple[str, bytes]:
    name = agent.get("attachment")
    if name not in [attached for attached, _ in planned.attachments]:
        raise KpxError(f"{planned.path}: ssh_agent attachment {name!r} not attached")
    return KEEAGENT, keeagent_settings(name, int(agent.get("lifetime", 3600)),
                                       bool(agent.get("add_at_open")), bool(agent.get("confirm")))
