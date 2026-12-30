import logging
from pathlib import Path

from kpx_mcp.config import load_config
from kpx_mcp.entries.attachments import pick_attachment
from kpx_mcp.entries.references import entry_path, find_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.log import details
from kpx_mcp.storage.files import PRIVATE_MODE, write_private
from kpx_mcp.storage.vault import vault

logger = logging.getLogger(__name__)


def attachment_import(ref: str, file_path: str, name: str | None = None,
                      replace: bool = False) -> dict:
    src = Path(file_path).expanduser()
    if not src.is_file():
        raise KpxError(f"file not found: {src}")
    data = src.read_bytes()
    name = name or src.name
    c = load_config()
    with vault(write=True, c=c) as kp:
        e = find_entry(kp, ref)
        old = [a for a in e.attachments if a.filename == name]
        if old and not replace:
            raise KpxError(f"attachment '{name}' already on {entry_path(e)} (pass replace)")
        e.save_history()
        for a in old:
            e.delete_attachment(a)
        bid = kp.add_binary(data, protected=True)
        e.add_attachment(bid, name)
        path = entry_path(e)
    logger.info("attachment_import", extra=details(
        target=path, name=name, size=len(data), source=str(src)))
    return {"path": path, "attachment": name, "size": len(data), "replaced": bool(old)}


def attachment_export(ref: str, dest_path: str, name: str | None = None,
                      overwrite: bool = False) -> dict:
    with vault() as kp:
        e = find_entry(kp, ref)
        a = pick_attachment(e, name)
        data, fname, path = a.data, a.filename, entry_path(e)
    dest = Path(dest_path).expanduser()
    if dest.is_dir():
        dest = dest / fname
    write_private(dest, data, overwrite)
    logger.info("attachment_export", extra=details(target=path, name=fname, dest=str(dest)))
    return {"path": path, "attachment": fname, "written": str(dest), "size": len(data), "mode": PRIVATE_MODE}
