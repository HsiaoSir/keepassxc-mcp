import logging
import re

from pykeepass.entry import Entry

from kpx_mcp.entries.attachments import pick_attachment
from kpx_mcp.entries.fields import read_field
from kpx_mcp.entries.references import entry_path, find_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.integrations.ssh_agent.agent import load_private_key
from kpx_mcp.integrations.ssh_agent.keeagent import KEEAGENT, keeagent_attachment
from kpx_mcp.log import details
from kpx_mcp.storage.vault import vault

logger = logging.getLogger(__name__)
_KEY_HINT = re.compile(r"(^id_|\.pem$|\.key$|private)", re.I)


def ssh_add(ref: str, attachment: str | None = None, attribute: str | None = None,
            lifetime: int = 3600, confirm: bool = False) -> dict:
    lifetime = int(lifetime)
    with vault() as kp:
        e = find_entry(kp, ref)
        if attribute:
            key, source = read_field(e, attribute).encode(), f"attr:{attribute}"
        else:
            name = attachment or keeagent_attachment(e) or _only_key_attachment(e)
            key, source = pick_attachment(e, name).data, f"attachment:{name}"
        passphrase = e.password or ""
        path = entry_path(e)
    if b"PRIVATE KEY" not in key:
        raise KpxError(f"{source} on {path} does not look like a private key")
    message = load_private_key(key if key.endswith(b"\n") else key + b"\n", passphrase, lifetime, confirm)
    logger.info("ssh_add", extra=details(target=path, source=source, lifetime=lifetime))
    return {"path": path, "source": source, "lifetime_seconds": lifetime, "ssh_add": message}


def _only_key_attachment(e: Entry) -> str:
    names: list[str] = [a.filename for a in e.attachments]
    possible = [n for n in names if n != KEEAGENT and not n.endswith(".pub")]
    candidates = [n for n in possible if _KEY_HINT.search(n)] or possible
    if len(candidates) != 1:
        raise KpxError("name the key attachment; found: " + ", ".join(names))
    return candidates[0]
