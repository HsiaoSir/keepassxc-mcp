import logging
import re
from pathlib import Path

from pykeepass.entry import Entry

from kpx_mcp.entries.attributes import attributes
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
from kpx_mcp.injection.formats import Replacement, fill, line_number
from kpx_mcp.log import details
from kpx_mcp.storage.file_access import allowed_path
from kpx_mcp.storage.files import PRIVATE_MODE, write_private
from kpx_mcp.storage.vault import vault

logger = logging.getLogger(__name__)


def render_text(template: str, format: str | None, target: Path) -> tuple[str, dict[str, str]]:
    replacements: list[Replacement] = []
    fields: dict[str, str] = {}
    values: dict[str, str] = {}
    with vault() as kp:
        for uri in find_uris(template):
            number = line_number(template, uri.start())
            if not is_readable(uri):
                raise KpxError(f"line {number}: {UNREADABLE}")
            text = uri[0]
            loc, field = parse_ref(text)
            e = find_entry(kp, loc)
            if field and _is_cut_short(template, uri, field, e):
                raise KpxError(f"line {number}: the field name goes on after a space or sign; "
                               "write it as #{Field name}")
            if text not in values:
                values[text] = read_field(e, field)
                fields[text] = f"{entry_path(e)}#{field or 'password'}"
            replacements.append(Replacement(uri.start(), uri.end(), values[text]))
    return fill(template, replacements, format, target), fields


def _is_cut_short(template: str, uri: re.Match, field: str, e: Entry) -> bool:
    if uri[0].endswith("}"):
        return False
    start = uri.end() - len(field)
    return any(len(name) > len(field) and template.startswith(name, start) for name in attributes(e))


def render_env(output_path: str, template_path: str | None = None,
               template: str | None = None, overwrite: bool = False,
               format: str | None = None) -> dict:
    if (template_path is None) == (template is None):
        raise KpxError("give exactly one of template_path or template")
    text = allowed_path(template_path).read_text(encoding="utf-8") if template_path else template
    dest = allowed_path(output_path)
    out, fields = render_text(text or "", format, dest)
    write_private(dest, out.encode(), overwrite)
    logger.info("render_env", extra=details(target=str(dest), refs=list(fields.values()), template=template_path))
    return {"written": str(dest), "mode": PRIVATE_MODE, "references": list(fields), "count": len(fields)}
