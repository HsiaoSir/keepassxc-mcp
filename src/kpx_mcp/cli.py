import argparse
import getpass
import io
import json
import sys
from dataclasses import dataclass

from kpx_mcp.config import load_config
from kpx_mcp.editing.attachments import attachment_export, attachment_import
from kpx_mcp.editing.entries import add_entry, delete, set_entry
from kpx_mcp.entries.passwords import generate_password
from kpx_mcp.errors import KpxError, describe_error
from kpx_mcp.importing.spec import import_spec
from kpx_mcp.injection.formats import FORMATS
from kpx_mcp.injection.render import render_env
from kpx_mcp.injection.run import run_with_secrets
from kpx_mcp.injection.ssh_key import ssh_add
from kpx_mcp.locating.scan import locate
from kpx_mcp.log import configure, new_request_id, request
from kpx_mcp.lookup.doctor import doctor
from kpx_mcp.lookup.groups import groups
from kpx_mcp.lookup.hosts import host
from kpx_mcp.lookup.lint import lint
from kpx_mcp.lookup.reading import get_entry, get_secret, totp
from kpx_mcp.lookup.search import search
from kpx_mcp.storage.credentials import init_database, login, logout
from kpx_mcp.storage.settings import current_settings, use_database


@dataclass(frozen=True)
class ExitStatus:
    code: int
    output: object = None


def _kv(items: list[str] | None) -> dict[str, str] | None:
    if not items:
        return None
    out = {}
    for position, it in enumerate(items, 1):
        if "=" not in it:
            raise KpxError(f"argument {position} is not NAME=VALUE")
        k, v = it.split("=", 1)
        out[k] = v
    return out


def _hidden_values(a: argparse.Namespace) -> dict[str, str]:
    wanted = [name for name in ("password", "otp") if getattr(a, name) == "-"]
    wanted += [f"attribute {k}" for k in a.secret_attr]
    if not wanted:
        return {}
    if sys.stdin.isatty():
        values = [getpass.getpass(f"{name}: ") for name in wanted]
    else:
        text = sys.stdin.read().rstrip("\n")
        values = [text] if len(wanted) == 1 else text.split("\n")
    if len(values) != len(wanted) or not all(values):
        raise KpxError(f"expected on stdin, one per line: {', '.join(wanted)}")
    return dict(zip(wanted, values, strict=True))


def _edits(a: argparse.Namespace) -> dict:
    hidden = _hidden_values(a)
    attributes = _kv(a.attr) or {}
    if repeated := set(attributes) & set(a.secret_attr):
        raise KpxError(f"given with both --attr and --secret-attr: {', '.join(sorted(repeated))}")
    attributes |= {k: hidden[f"attribute {k}"] for k in a.secret_attr}
    return dict(username=a.username, password=hidden.get("password", a.password), generate=a.generate, url=a.url,
                notes=a.notes, tags=a.tags, attributes=attributes, protected=[*(a.protect or []), *a.secret_attr],
                otp=hidden.get("otp", a.otp))


def _master_password(from_stdin: bool, repeat: bool = False) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    password = getpass.getpass("Master password: ")
    if repeat and getpass.getpass("Repeat master password: ") != password:
        raise KpxError("the passwords do not match")
    return password


def build() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kpx", description="KeePassXC vault tool (JSON output)")
    sp = p.add_subparsers(dest="cmd", required=True)

    s = sp.add_parser("config", help="show or choose the database; never creates or changes one")
    s.add_argument("database", nargs="?", help="an existing database to use from now on")
    s.add_argument("--keyfile", metavar="PATH", help="its key file; '' for none")
    s.add_argument("--backup-dir", metavar="PATH", help="folder for backups; '' for the default")

    s.add_argument("--host-skip-group", metavar="GROUP", action="append",
                   help="group that the host lookup leaves out; repeat for several, '' for none")

    s = sp.add_parser("init", help="create a database, unlocked by a master password, a key file or both")
    s.add_argument("database", nargs="?", help="where to create it; it is used from now on")
    s.add_argument("--keyfile", metavar="PATH", help="key file, created if it does not exist")
    s.add_argument("--password", action="store_true",
                   help="ask for a master password and keep it in the system keychain")
    s.add_argument("--stdin", action="store_true", help="read the master password from stdin")

    s = sp.add_parser("login", help="keep the master password in the system keychain")
    s.add_argument("--stdin", action="store_true", help="read the master password from stdin")

    sp.add_parser("logout", help="remove the master password from the system keychain")

    s = sp.add_parser("search", help="find entries (no secrets)")
    s.add_argument("query", nargs="?", default="")
    s.add_argument("--group")
    s.add_argument("--tag")
    s.add_argument("--regex", action="store_true")
    s.add_argument("--limit", type=int, default=100)

    s = sp.add_parser("groups", help="list groups and how many entries each holds")
    s.add_argument("parent", nargs="?", help="only below this group")
    s.add_argument("--limit", type=int, default=200)

    s = sp.add_parser("get", help="entry metadata")
    s.add_argument("ref")
    s.add_argument("--reveal", action="store_true")

    s = sp.add_parser("secret", help="print one secret value")
    s.add_argument("ref")
    s.add_argument("--field")
    s.add_argument("--raw", action="store_true", help="print only the value")

    def edit_args(s: argparse.ArgumentParser) -> None:
        s.add_argument("--username")
        s.add_argument("--password", help="'-' asks for it, or reads it from stdin")
        s.add_argument("--generate", type=int, metavar="LEN")
        s.add_argument("--url")
        s.add_argument("--notes")
        s.add_argument("--tag", action="append", dest="tags")
        s.add_argument("--attr", action="append", metavar="NAME=VALUE",
                       help="not for secrets: other programs can see the command line")
        s.add_argument("--secret-attr", action="append", metavar="NAME", default=[],
                       help="protected attribute whose value is asked for, or read from stdin")
        s.add_argument("--protect", action="append", metavar="NAME")
        s.add_argument("--otp", help="otpauth:// URI or base32 secret; '-' asks for it, or reads it from stdin")

    s = sp.add_parser("add", help="create an entry at Group/Title")
    s.add_argument("path")
    edit_args(s)

    s = sp.add_parser("set", help="update entries")
    s.add_argument("refs", nargs="+")
    edit_args(s)
    s.add_argument("--title")
    s.add_argument("--add-tag", action="append")
    s.add_argument("--remove-tag", action="append")
    s.add_argument("--del-attr", action="append")
    s.add_argument("--unprotect", action="append", metavar="NAME", help="stop protecting an attribute")
    s.add_argument("--move-to")

    s = sp.add_parser("rm", help="delete entries (Recycle Bin unless --permanent)")
    s.add_argument("refs", nargs="+")
    s.add_argument("--permanent", action="store_true")
    s.add_argument("--group", action="store_true", help="refs are groups")

    s = sp.add_parser("totp", help="current TOTP code")
    s.add_argument("ref")

    s = sp.add_parser("attach", help="import a file as attachment")
    s.add_argument("ref")
    s.add_argument("file")
    s.add_argument("--name")
    s.add_argument("--replace", action="store_true")

    s = sp.add_parser("export", help="export an attachment (mode 600)")
    s.add_argument("ref")
    s.add_argument("dest")
    s.add_argument("--name")
    s.add_argument("--overwrite", action="store_true")

    s = sp.add_parser("ssh-add", help="load a key into ssh-agent via stdin")
    s.add_argument("ref")
    s.add_argument("--attachment")
    s.add_argument("--attribute")
    s.add_argument("-t", "--lifetime", type=int, default=3600)
    s.add_argument("-c", "--confirm", action="store_true")

    s = sp.add_parser("render", help="render kp:// template to a 600 file")
    s.add_argument("template", help="template file, or '-' for stdin")
    s.add_argument("output")
    s.add_argument("--no-overwrite", action="store_true")
    s.add_argument("--format", choices=FORMATS, help="shell: for source; dotenv: for dotenv libraries; "
                   "raw: as it is (default, but .env files then take only harmless values)")

    s = sp.add_parser("host", help="look up a host by name, IP or ssh alias")
    s.add_argument("query")
    s.add_argument("--site")

    s = sp.add_parser("lint", help="broken references, repeated and expired secrets (paths only)")
    s.add_argument("--days", type=int, default=30, help="expiring window")
    s.add_argument("--hygiene", action="store_true", help="also list entries without notes, tags or URL")

    s = sp.add_parser("import", help="create/update entries from a locator spec (JSON)")
    s.add_argument("spec")
    s.add_argument("--dry-run", action="store_true")

    s = sp.add_parser("locate", help="which vault entry holds this file / .env line (paths only)")
    s.add_argument("paths", nargs="+")
    s.add_argument("-r", "--recursive", action="store_true")
    s.add_argument("--min-len", type=int, default=8)
    s.add_argument("--problems", action="store_true", help="only unvaulted, partial, broken-ref")

    s = sp.add_parser("run", help="run a command with vault values in its env (one vault open)")
    s.add_argument("--env", action="append", metavar="NAME=kp://...", default=[])
    s.add_argument("--askpass", metavar="kp://...",
                   help="answer ssh/sudo password prompts with this value")
    s.add_argument("command", nargs=argparse.REMAINDER, help="-- command args...")

    sp.add_parser("doctor", help="check configuration, permissions, vault and tools (no secrets)")

    s = sp.add_parser("gen", help="generate a password (not stored)")
    s.add_argument("length", nargs="?", type=int, default=32)
    s.add_argument("--no-symbols", action="store_true")
    return p


def run(a: argparse.Namespace) -> object:
    c = a.cmd
    if c == "init":
        password = _master_password(a.stdin, repeat=True) if a.password or a.stdin else None
        return init_database(a.database, a.keyfile, password)
    if c == "config":
        if (a.database, a.keyfile, a.backup_dir, a.host_skip_group) == (None,) * 4:
            return current_settings()
        return use_database(a.database, a.keyfile, a.backup_dir, a.host_skip_group)
    if c == "login":
        return login(_master_password(a.stdin))
    if c == "logout":
        return logout()
    if c == "search":
        return search(a.query, group=a.group, tag=a.tag, regex=a.regex, limit=a.limit)
    if c == "groups":
        return groups(a.parent, limit=a.limit)
    if c == "get":
        return get_entry(a.ref, reveal=a.reveal)
    if c == "secret":
        r = get_secret(a.ref, a.field)
        if a.raw:
            sys.stdout.write(r["value"] + ("\n" if sys.stdout.isatty() else ""))
            return None
        return r
    if c == "add":
        return add_entry(a.path, **_edits(a))
    if c == "set":
        return set_entry(a.refs, title=a.title, add_tags=a.add_tag, remove_tags=a.remove_tag,
                              delete_attributes=a.del_attr, move_to=a.move_to, unprotected=a.unprotect, **_edits(a))
    if c == "rm":
        return delete(a.refs, permanent=a.permanent, group=a.group)
    if c == "totp":
        return totp(a.ref)
    if c == "attach":
        return attachment_import(a.ref, a.file, name=a.name, replace=a.replace)
    if c == "export":
        return attachment_export(a.ref, a.dest, name=a.name, overwrite=a.overwrite)
    if c == "ssh-add":
        return ssh_add(a.ref, attachment=a.attachment, attribute=a.attribute,
                            lifetime=a.lifetime, confirm=a.confirm)
    if c == "render":
        if a.template == "-":
            return render_env(a.output, template=sys.stdin.read(), overwrite=not a.no_overwrite, format=a.format)
        return render_env(a.output, template_path=a.template, overwrite=not a.no_overwrite, format=a.format)
    if c == "host":
        return host(a.query, site=a.site)
    if c == "lint":
        return lint(a.days, hygiene=a.hygiene)
    if c == "import":
        return import_spec(a.spec, dry_run=a.dry_run)
    if c == "locate":
        return locate(a.paths, recursive=a.recursive, min_len=a.min_len, only_problems=a.problems)
    if c == "run":
        cmd = a.command[1:] if a.command[:1] == ["--"] else a.command
        return ExitStatus(run_with_secrets(cmd, env=_kv(a.env), askpass=a.askpass))
    if c == "doctor":
        report = doctor()
        return report if report["ok"] else ExitStatus(1, report)
    if c == "gen":
        return {"password": generate_password(a.length, symbols=not a.no_symbols)}
    raise KpxError(f"unknown command {c}")


def main(argv: list[str] | None = None) -> int:
    a = build().parse_args(argv)
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    request_id = new_request_id()
    try:
        configure(load_config())
        with request("cli", a.cmd, request_id):
            out = run(a)
    except Exception as e:
        print(json.dumps({"error": describe_error(e), "request_id": request_id}, ensure_ascii=False),
              file=sys.stderr)
        return 1
    output = out.output if isinstance(out, ExitStatus) else out
    if output is not None:
        print(json.dumps(output, ensure_ascii=False, indent=2))
    if isinstance(out, ExitStatus):
        raise SystemExit(out.code)
    return 0


if __name__ == "__main__":
    sys.exit(main())
