import functools
import logging
from collections.abc import Callable
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from kpx_mcp.config import load_config
from kpx_mcp.editing.attachments import attachment_export, attachment_import
from kpx_mcp.editing.entries import add_entry, delete, set_entry
from kpx_mcp.errors import describe_error
from kpx_mcp.importing.spec import import_spec
from kpx_mcp.injection.render import render_env
from kpx_mcp.injection.ssh_key import ssh_add
from kpx_mcp.locating.scan import locate
from kpx_mcp.log import configure, details, new_request_id, request
from kpx_mcp.lookup.hosts import host
from kpx_mcp.lookup.lint import lint
from kpx_mcp.lookup.reading import get_entry, get_secret, totp
from kpx_mcp.lookup.search import search

logger = logging.getLogger(__name__)

mcp = MCPServer(
    "keepassxc",
    instructions=(
        "Local KeePassXC vault (default ~/Vaults/ai.kdbx, key file ~/.config/kpx/ai.key). "
        "Refer to entries as 'Group/Sub/Title', 'kp://Group/Title#field' or 'uuid:<hex>'. "
        "Each call reopens the vault, so take the shortest path: kp_host for an IP, host name "
        "or ssh alias, kp_search for keywords, then pass the returned ref to the next tool. "
        "kp_search and kp_get_entry never return secret values; use kp_get_secret, kp_totp "
        "or kp_render_env when a secret is needed. Deletes and multi-entry edits are "
        "backed up first; every operation is logged without values."
    ),
)

RO = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
RW = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
DEL = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False)


def _logged(fn: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(fn)
    def inner(*a, **kw):
        request_id = new_request_id()
        try:
            with request("mcp", fn.__name__, request_id):
                return fn(*a, **kw)
        except Exception as e:
            raise ToolError(f"{describe_error(e)} (request_id {request_id})") from None
    return inner


@mcp.tool(annotations=RO)
@_logged
def kp_search(query: str = "", group: str | None = None, tag: str | None = None,
              regex: bool = False, limit: int = 100) -> dict[str, Any]:
    """Find entries. Matches title, username, URL, notes, tags and attribute names
    (case-insensitive; never secret values). Several words may match in different
    fields; whole-phrase matches come first. total > count means more matches exist.
    Optional group path, exact tag, regex.
    Recycle Bin is skipped. Returns path, ref (pass it to other tools), uuid, username, url, tags, attribute and
    attachment names, has_password, has_totp."""
    return search(query, group=group, tag=tag, regex=regex, limit=limit)


@mcp.tool(annotations=RO)
@_logged
def kp_get_entry(ref: str, reveal: bool = False) -> dict[str, Any]:
    """Full entry metadata: fields, notes, custom attributes, tags, attachments
    (name, size), expiry. Password and protected attributes are masked unless
    reveal=true."""
    return get_entry(ref, reveal=reveal)


@mcp.tool(annotations=RO)
@_logged
def kp_get_secret(ref: str, field: str | None = None) -> dict[str, Any]:
    """Return one secret value in plaintext. field: password (default), username,
    url, notes, otp (the otpauth URI), totp (current code) or any custom attribute
    name. A 'kp://Group/Title#field' ref may carry the field."""
    return get_secret(ref, field)


@mcp.tool(annotations=RW)
@_logged
def kp_add(path: str, username: str = "", password: str | None = None,
           generate: int | None = None, url: str | None = None, notes: str | None = None,
           tags: list[str] | None = None, attributes: dict[str, str] | None = None,
           protected: list[str] | None = None, otp: str | None = None) -> dict[str, Any]:
    """Create an entry at 'Group/Sub/Title' (groups are created as needed). With no
    password, a 32-char one is generated (or `generate` chars). attributes are
    custom string fields; names listed in `protected` are stored protected. otp
    takes an otpauth:// URI or a base32 secret. Fails if the title exists."""
    return add_entry(path, username=username, password=password, url=url, notes=notes,
                          tags=tags, attributes=attributes, protected=protected, otp=otp,
                          generate=generate)


@mcp.tool(annotations=RW)
@_logged
def kp_set(refs: list[str], title: str | None = None, username: str | None = None,
           password: str | None = None, generate: int | None = None, url: str | None = None,
           notes: str | None = None, tags: list[str] | None = None,
           add_tags: list[str] | None = None, remove_tags: list[str] | None = None,
           attributes: dict[str, str] | None = None, protected: list[str] | None = None,
           delete_attributes: list[str] | None = None, otp: str | None = None,
           move_to: str | None = None) -> dict[str, Any]:
    """Update one or more entries (only the arguments you give change). `generate`
    sets a new random password of that length. tags replaces all tags; add_tags /
    remove_tags edit them. move_to moves into a group path. The previous version is
    kept in entry history; editing more than one entry backs up the vault first."""
    return set_entry(refs, title=title, username=username, password=password,
                          generate=generate, url=url, notes=notes, tags=tags,
                          add_tags=add_tags, remove_tags=remove_tags, attributes=attributes,
                          protected=protected, delete_attributes=delete_attributes, otp=otp,
                          move_to=move_to)


@mcp.tool(annotations=DEL)
@_logged
def kp_delete(refs: list[str], permanent: bool = False, group: bool = False) -> dict[str, Any]:
    """Delete entries (or groups with group=true). Backs up the vault with a
    timestamp first. Default moves to the Recycle Bin; permanent=true removes."""
    return delete(refs, permanent=permanent, group=group)


@mcp.tool(annotations=RO)
@_logged
def kp_totp(ref: str) -> dict[str, Any]:
    """Current TOTP code for an entry, with seconds remaining."""
    return totp(ref)


@mcp.tool(annotations=RW)
@_logged
def kp_attachment_import(ref: str, file_path: str, name: str | None = None,
                         replace: bool = False) -> dict[str, Any]:
    """Attach a local file to an entry (name defaults to the file name). The
    original file is left in place."""
    return attachment_import(ref, file_path, name=name, replace=replace)


@mcp.tool(annotations=RW)
@_logged
def kp_attachment_export(ref: str, dest_path: str, name: str | None = None,
                         overwrite: bool = False) -> dict[str, Any]:
    """Write an entry's attachment to dest_path (a file or a directory) with mode
    600. name may be omitted when the entry has a single attachment."""
    return attachment_export(ref, dest_path, name=name, overwrite=overwrite)


@mcp.tool(annotations=RW)
@_logged
def kp_ssh_add(ref: str, attachment: str | None = None, attribute: str | None = None,
               lifetime: int = 3600, confirm: bool = False) -> dict[str, Any]:
    """Load an entry's private key into ssh-agent via stdin (`ssh-add -t <lifetime> -`),
    never writing it to disk. Key source: the named attachment or attribute, else the
    single key-like attachment. The entry password is used as the passphrase."""
    return ssh_add(ref, attachment=attachment, attribute=attribute,
                        lifetime=lifetime, confirm=confirm)


@mcp.tool(annotations=RW)
@_logged
def kp_render_env(output_path: str, template_path: str | None = None,
                  template: str | None = None, overwrite: bool = True) -> dict[str, Any]:
    """Render a template (file or inline text) replacing every
    kp://Group/Title[#field] with its value; write output_path with mode 600.
    Returns the references used, not their values."""
    return render_env(output_path, template_path=template_path, template=template,
                           overwrite=overwrite)


@mcp.tool(annotations=RO)
@_logged
def kp_host(query: str, site: str | None = None) -> dict[str, Any]:
    """Find a host by name, IP, ssh alias or address. Hosts are groups <Site>/<Host>/
    with one entry per login (title like "SSH root"); shared passwords are KeePass
    {REF} fields pointing at Shared/... entries. Returns addresses, ssh alias, jump
    host and each login with the shared credential it uses (no values; fetch with
    kp_get_secret on the login path). The same private IP can exist in several
    sites: then all matches come back with ambiguous=true; pass site (AMS, LON, FRA,
    NYC, SFO, MAD, Build, Lab) to pick one."""
    return host(query, site=site)


@mcp.tool(annotations=RO)
@_logged
def kp_lint(expiring_days: int = 30) -> dict[str, Any]:
    """Vault hygiene report, paths only: broken {REF}s, the same secret stored in
    several entries (should be one Shared/ entry plus references), entries missing
    notes or tags, site logins without URL, expired and soon-expiring entries.
    Run after bulk changes."""
    return lint(expiring_days)


@mcp.tool(annotations=RW)
@_logged
def kp_import_spec(spec_path: str, dry_run: bool = False) -> dict[str, Any]:
    """Create or update many entries from a JSON locator spec. The spec names where
    each value lives in existing files (line + code span / table cell / anchors,
    line ranges for keys, dotenv keys, whole files as attachments), never the value.
    Everything is resolved before writing; the vault is backed up first. Returns
    paths and field names only. Use dry_run to check locators."""
    return import_spec(spec_path, dry_run=dry_run)


@mcp.tool(annotations=RO)
@_logged
def kp_locate(paths: list[str], recursive: bool = False, min_len: int = 8,
              only_problems: bool = False) -> dict[str, Any]:
    """Is a file's content already in the vault, and where? For each file (or
    folder; recursive walks subfolders) compares the whole file and each
    KEY=VALUE / line against every stored password, attribute and attachment by
    SHA-256. Returns per file: status (vaulted, partial, unvaulted, broken-ref,
    no-secrets-detected), the vault paths#fields holding it, line numbers and key
    names of secret-looking values not yet stored, and whether kp:// references
    in it resolve. Never returns values. Use before importing (skip what is
    stored) and after replacing values with kp:// refs (check none are broken)."""
    return locate(paths, recursive=recursive, min_len=min_len, only_problems=only_problems)


def main() -> None:
    config = load_config()
    configure(config)
    logger.info("service_started", extra=details(log_level=config.log_level))
    try:
        mcp.run()
    except Exception:
        logger.error("service_failed", exc_info=True)
        raise
    finally:
        logger.info("service_stopped")


if __name__ == "__main__":
    main()
