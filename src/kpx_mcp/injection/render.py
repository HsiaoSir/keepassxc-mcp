import logging
import re
from pathlib import Path

from kpx_mcp.entries.fields import read_field
from kpx_mcp.entries.references import KP_URI_RE, find_entry, parse_ref
from kpx_mcp.errors import KpxError
from kpx_mcp.log import details
from kpx_mcp.storage.files import PRIVATE_MODE, write_private
from kpx_mcp.storage.vault import vault

logger = logging.getLogger(__name__)


def render_text(template: str) -> tuple[str, list[str]]:
    refs: list[str] = []
    with vault() as kp:
        cache: dict[str, str] = {}

        def sub(m: re.Match) -> str:
            uri = m.group(0)
            if uri not in cache:
                loc, field = parse_ref(uri)
                cache[uri] = read_field(find_entry(kp, loc), field)
                refs.append(uri)
            return cache[uri]

        out = KP_URI_RE.sub(sub, template)
    return out, refs


def render_env(output_path: str, template_path: str | None = None,
               template: str | None = None, overwrite: bool = True) -> dict:
    if (template_path is None) == (template is None):
        raise KpxError("give exactly one of template_path or template")
    text = Path(template_path).expanduser().read_text(encoding="utf-8") if template_path else template
    out, refs = render_text(text or "")
    dest = Path(output_path).expanduser()
    write_private(dest, out.encode(), overwrite)
    logger.info("render_env", extra=details(target=str(dest), refs=refs, template=template_path))
    return {"written": str(dest), "mode": PRIVATE_MODE, "references": refs, "count": len(refs)}
