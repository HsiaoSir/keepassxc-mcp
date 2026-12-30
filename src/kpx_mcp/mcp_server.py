import functools
import logging
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from kpx_mcp import mcp_parameters as p
from kpx_mcp.config import Config, load_config, no_database_configured
from kpx_mcp.editing.attachments import attachment_export, attachment_import
from kpx_mcp.editing.entries import add_entry, delete, set_entry
from kpx_mcp.entries.scope import limited_to
from kpx_mcp.errors import KpxError, describe_error
from kpx_mcp.importing.spec import import_spec
from kpx_mcp.injection.render import render_env
from kpx_mcp.injection.ssh_key import ssh_add
from kpx_mcp.locating.scan import locate
from kpx_mcp.log import configure, details, new_request_id, request
from kpx_mcp.lookup.groups import groups
from kpx_mcp.lookup.hosts import host
from kpx_mcp.lookup.lint import lint
from kpx_mcp.lookup.reading import get_entry, get_secret, totp
from kpx_mcp.lookup.search import search
from kpx_mcp.storage.file_access import files_limited_by
from kpx_mcp.storage.unlocked import keep_unlocked

logger = logging.getLogger(__name__)

RO = ToolAnnotations(read_only_hint=True, open_world_hint=False)
RW = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)
DESTRUCTIVE = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=False)


class Permission(StrEnum):
    WRITE = "KPX_MCP_WRITE"
    REVEAL = "KPX_MCP_REVEAL"
    FILES = "KPX_MCP_FILES"


@dataclass(frozen=True)
class Tool:
    function: Callable[..., Any]
    annotations: ToolAnnotations
    permissions: frozenset[Permission]


TOOLS: list[Tool] = []


def tool(annotations: ToolAnnotations, *permissions: Permission) -> Callable[..., Any]:
    def register(fn: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(fn)
        def inner(*a: Any, **kw: Any) -> Any:
            request_id = new_request_id()
            try:
                with request("mcp", fn.__name__, request_id):
                    config = load_config()
                    with (limited_to(config.mcp_groups), files_limited_by(config),
                          keep_unlocked(config.mcp_cache_seconds)):
                        return fn(*a, **kw)
            except Exception as e:
                raise ToolError(f"{describe_error(e)} (request_id {request_id})") from None
        TOOLS.append(Tool(inner, annotations, frozenset(permissions)))
        return inner
    return register


def create_server(config: Config, problem: str | None = None) -> MCPServer:
    granted = set()
    if config.mcp_write:
        granted.add(Permission.WRITE)
    if config.mcp_reveal:
        granted.add(Permission.REVEAL)
    if config.mcp_files:
        granted.add(Permission.FILES)
    server = MCPServer("keepassxc", instructions=_instructions(config, problem))
    for item in TOOLS:
        if item.permissions <= granted:
            server.add_tool(item.function, description=" ".join((item.function.__doc__ or "").split()),
                            annotations=item.annotations)
    return server


def _instructions(config: Config, problem: str | None) -> str:
    text = (f"NOT READY, every call fails until the user fixes this: {problem}. " if problem else "") + (
        "Local KeePassXC vault. "
        "Pass the returned ref unchanged to refer to an entry; append #FIELD or #{Field name} for a field. "
        "'Group/Sub/Title' and 'kp://{Group/Title}#FIELD' also work, unless several entries share that path. "
        f"{'Take' if config.mcp_cache_seconds else 'Each call reopens the vault, so take'} the shortest path: "
        "kp_host for an IP, host name, website or ssh alias, kp_search for anything else, then pass the "
        "returned ref to the next tool. "
        "Passwords, protected attributes and OTP secrets are masked in search results and entries; notes and "
        "unprotected attributes are shown as they are. "
        "Every operation is logged without values. "
    )
    if config.mcp_reveal:
        text += ("kp_get_entry shows secret values only with reveal=true. "
                 "Use that, kp_get_secret or kp_totp only when a secret is needed. ")
    else:
        text += ("Secret values are not available here. When a command needs one, give the user a "
                 "'kpx run --env NAME=kp://{Group/Title} -- command' line to run. ")
    if config.mcp_write:
        text += "Deletes and multi-entry edits are backed up first. "
    else:
        text += "The vault is read-only here. "
    if config.mcp_files:
        directories = ", ".join(str(directory) for directory in config.mcp_file_dirs)
        text += f"Files can be read and written only by absolute path in: {directories}. "
    if config.mcp_groups:
        text += "Only some groups are visible; an entry outside them is reported as not found. "
    return text.strip()


@tool(RO)
def kp_search(query: p.Query = "", group: p.InGroup = None, tag: p.Tag = None, regex: p.Regex = False,
              limit: p.Limit = 100) -> dict[str, Any]:
    """Find entries by title, username, URL, notes, tags, attribute names and
    unprotected attribute values, ignoring case. Passwords and protected attributes
    are neither searched nor returned. Words may match in different fields; whole
    phrases come first. total > count means more matches exist. The Recycle Bin is
    skipped."""
    return search(query, group=group, tag=tag, regex=regex, limit=limit)


@tool(RO)
def kp_groups(parent: p.InGroup = None, limit: p.Limit = 200) -> dict[str, Any]:
    """List group paths and how many entries each holds directly. Use it to choose a
    group for kp_search, kp_add or move_to. Groups that share a path also have a ref."""
    return groups(parent, limit=limit)


@tool(RO)
def kp_get_entry(ref: p.Ref, reveal: p.Reveal = False) -> dict[str, Any]:
    """One entry with notes, attributes, attachments (name, size) and expiry.
    Password and protected attributes are masked unless reveal=true."""
    if reveal and not load_config().mcp_reveal:
        raise KpxError(f"revealing values is off; the user can allow it with {Permission.REVEAL}=1")
    return get_entry(ref, reveal=reveal)


@tool(RO, Permission.REVEAL)
def kp_get_secret(ref: p.Ref, field: p.SecretField = None) -> dict[str, Any]:
    """Return one secret value in plaintext. The ref may carry the field: ref#FIELD
    or ref#{Field name}."""
    return get_secret(ref, field)


@tool(RW, Permission.WRITE)
def kp_add(path: p.NewPath, username: p.Username = "", password: p.Password = None, generate: p.Generate = None,
           url: p.Url = None, notes: p.Notes = None, tags: p.Tags = None, attributes: p.Attributes = None,
           protected: p.Protected = None, otp: p.Otp = None) -> dict[str, Any]:
    """Create an entry. Without a password, a random one of 32 characters is set.
    Attributes that are not protected are visible in every search; warnings names
    those that look like secrets. Fails if the title exists."""
    return add_entry(path, username=username or "", password=password, url=url, notes=notes, tags=tags,
                     attributes=attributes, protected=protected, otp=otp, generate=generate)


@tool(DESTRUCTIVE, Permission.WRITE)
def kp_set(refs: p.Refs, title: p.Title = None, username: p.Username = None, password: p.Password = None,
           generate: p.Generate = None, url: p.Url = None, notes: p.Notes = None, tags: p.Tags = None,
           add_tags: p.AddTags = None, remove_tags: p.RemoveTags = None, attributes: p.Attributes = None,
           protected: p.Protected = None, unprotected: p.Unprotected = None,
           delete_attributes: p.DeleteAttributes = None, otp: p.Otp = None,
           move_to: p.MoveTo = None) -> dict[str, Any]:
    """Update entries; only the arguments you give change. tags replaces all tags.
    Attributes keep their protection and those not named stay. The version before is
    kept in the entry's history; changing several entries backs up the vault first."""
    return set_entry(refs, title=title, username=username, password=password, generate=generate, url=url,
                     notes=notes, tags=tags, add_tags=add_tags, remove_tags=remove_tags, attributes=attributes,
                     protected=protected, unprotected=unprotected, delete_attributes=delete_attributes, otp=otp,
                     move_to=move_to)


@tool(DESTRUCTIVE, Permission.WRITE)
def kp_delete(refs: p.Refs, permanent: p.Permanent = False, group: p.Groups = False) -> dict[str, Any]:
    """Move entries or groups to the Recycle Bin, after a backup of the vault."""
    return delete(refs, permanent=permanent, group=group)


@tool(RO, Permission.REVEAL)
def kp_totp(ref: p.Ref) -> dict[str, Any]:
    """Current TOTP code of an entry and the seconds it remains valid."""
    return totp(ref)


@tool(DESTRUCTIVE, Permission.WRITE, Permission.FILES)
def kp_attachment_import(ref: p.Ref, file_path: p.SourceFile, name: p.AttachmentName = None,
                         replace: p.Replace = False) -> dict[str, Any]:
    """Attach a local file to an entry. The file stays where it is."""
    return attachment_import(ref, file_path, name=name, replace=replace)


@tool(DESTRUCTIVE, Permission.REVEAL, Permission.FILES)
def kp_attachment_export(ref: p.Ref, dest_path: p.Destination, name: p.ChosenAttachment = None,
                         overwrite: p.Overwrite = False) -> dict[str, Any]:
    """Write an attachment to a file with mode 600."""
    return attachment_export(ref, dest_path, name=name, overwrite=overwrite)


@tool(RW, Permission.REVEAL)
def kp_ssh_add(ref: p.Ref, attachment: p.KeyAttachment = None, attribute: p.KeyAttribute = None,
               lifetime: p.Lifetime = 3600, confirm: p.Confirm = False) -> dict[str, Any]:
    """Load a private key into ssh-agent without writing it to disk. The entry's
    password is used as the passphrase."""
    return ssh_add(ref, attachment=attachment, attribute=attribute, lifetime=lifetime, confirm=confirm)


@tool(DESTRUCTIVE, Permission.REVEAL, Permission.FILES)
def kp_render_env(output_path: p.Output, template_path: p.TemplateFile = None, template: p.TemplateText = None,
                  overwrite: p.Overwrite = False, format: p.Format = None) -> dict[str, Any]:
    """Fill a template: every kp:// reference (a returned ref or kp://{Group/Title},
    with #FIELD or #{Field name} if needed) becomes its value. Writes a file with
    mode 600 and returns the references used, not the values. shell and dotenv need
    NAME=reference lines. Without format, a .env file takes only values without
    special characters."""
    return render_env(output_path, template_path=template_path, template=template, overwrite=overwrite,
                      format=format)


@tool(RO)
def kp_host(query: p.Host, site: p.Site = None) -> dict[str, Any]:
    """Find the logins of a host or website by URL, group name and the attributes
    HOSTS, HOSTNAME, SSH_ALIAS and ALIASES. Returns addresses, public attributes and
    each login with its ref, but no passwords. site is the top-level group;
    ambiguous=true means several sites match, so pass site to pick one."""
    return host(query, site=site)


@tool(RO)
def kp_lint(expiring_days: p.Days = 30, hygiene: p.Hygiene = False) -> dict[str, Any]:
    """Report problems, paths only: broken {REF}s, the same secret in several entries,
    expired and soon expiring entries. Missing notes, tags and URLs are only counted,
    unless hygiene=true."""
    return lint(expiring_days, hygiene=hygiene)


@tool(DESTRUCTIVE, Permission.WRITE, Permission.FILES)
def kp_import_spec(spec_path: p.Spec, dry_run: p.DryRun = False) -> dict[str, Any]:
    """Create or update many entries from a JSON spec that says where each value is
    in existing files (line and code span, table cell or anchor, line range, dotenv
    key, JSON path, whole file), never the value itself. Everything is resolved
    before writing, and the vault is backed up first. Returns paths and field names."""
    return import_spec(spec_path, dry_run=dry_run)


@tool(RO, Permission.REVEAL, Permission.FILES)
def kp_locate(paths: p.Paths, recursive: p.Recursive = False, min_len: p.MinLength = 8,
              only_problems: p.OnlyProblems = False) -> dict[str, Any]:
    """Check whether the secrets in files are stored in the vault, and where, without
    returning values. Compares each file, line and KEY=VALUE with every password,
    attribute and attachment. Returns a status per file (vaulted, partial, unvaulted,
    broken-ref, no-secrets-detected), the entries, and the lines and key names of
    values not stored yet. Use it before an import and after replacing values with
    kp:// references."""
    return locate(paths, recursive=recursive, min_len=min_len, only_problems=only_problems)


def main() -> None:
    try:
        config = load_config()
        problem = None if config.database else no_database_configured()
    except KpxError as error:
        config, problem = Config.without_settings(), str(error)
    configure(config)
    logger.info("service_started", extra=details(log_level=config.log_level))
    if problem:
        logger.error("not_configured", extra=details(error=problem))
    try:
        create_server(config, problem).run()
    except Exception:
        logger.error("service_failed", exc_info=True)
        raise
    finally:
        logger.info("service_stopped")


if __name__ == "__main__":
    main()
