import logging
import re
from pathlib import Path

from pykeepass.entry import Entry

from kpx_mcp.entries.fields import read_field
from kpx_mcp.entries.references import (
    UNREADABLE,
    entry_path,
    find_entry,
    find_uris,
    is_readable,
    parse_ref,
)
from kpx_mcp.errors import KpxError
from kpx_mcp.log import details
from kpx_mcp.storage.files import PRIVATE_MODE, write_private
from kpx_mcp.storage.vault import vault

logger = logging.getLogger(__name__)


def render_text(template: str) -> tuple[str, dict[str, str]]:
    parts: list[str] = []
    fields: dict[str, str] = {}
    values: dict[str, str] = {}
    position = 0
    with vault() as kp:
        for uri in find_uris(template):
            if not is_readable(uri):
                raise KpxError(f"line {_line(template, uri)}: {UNREADABLE}")
            text = uri[0]
            loc, field = parse_ref(text)
            e = find_entry(kp, loc)
            if field and _is_cut_short(template, uri, field, e):
                raise KpxError(f"line {_line(template, uri)}: the field name goes on after a space or sign; "
                               "write it as #{Field name}")
            if text not in values:
                values[text] = read_field(e, field)
                fields[text] = f"{entry_path(e)}#{field or 'password'}"
            parts += [template[position:uri.start()], values[text]]
            position = uri.end()
    return "".join([*parts, template[position:]]), fields


def _line(template: str, uri: re.Match) -> int:
    return template.count("\n", 0, uri.start()) + 1


def _is_cut_short(template: str, uri: re.Match, field: str, e: Entry) -> bool:
    if uri[0].endswith("}"):
        return False
    start = uri.end() - len(field)
    return any(len(name) > len(field) and template.startswith(name, start) for name in e.custom_properties)


def render_env(output_path: str, template_path: str | None = None,
               template: str | None = None, overwrite: bool = True) -> dict:
    if (template_path is None) == (template is None):
        raise KpxError("give exactly one of template_path or template")
    text = Path(template_path).expanduser().read_text(encoding="utf-8") if template_path else template
    out, fields = render_text(text or "")
    dest = Path(output_path).expanduser()
    write_private(dest, out.encode(), overwrite)
    logger.info("render_env", extra=details(target=str(dest), refs=list(fields.values()), template=template_path))
    return {"written": str(dest), "mode": PRIVATE_MODE, "references": list(fields), "count": len(fields)}
