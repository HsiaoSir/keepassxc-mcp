from pykeepass.attachment import Attachment
from pykeepass.entry import Entry

from kpx_mcp.entries.references import entry_path
from kpx_mcp.errors import KpxError


def pick_attachment(e: Entry, name: str | None) -> Attachment:
    atts = e.attachments
    if not atts:
        raise KpxError(f"no attachments on {entry_path(e)}")
    if name is None:
        if len(atts) > 1:
            raise KpxError("several attachments; name one: " + ", ".join(a.filename for a in atts))
        return atts[0]
    for a in atts:
        if a.filename == name:
            return a
    raise KpxError(f"attachment '{name}' not on {entry_path(e)}")
