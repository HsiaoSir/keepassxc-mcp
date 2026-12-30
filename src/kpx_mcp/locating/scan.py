import logging
from collections import Counter
from pathlib import Path

from pykeepass import PyKeePass

from kpx_mcp.entries.fields import read_field
from kpx_mcp.entries.references import find_entry, find_uris, is_readable, parse_ref
from kpx_mcp.entries.secret_names import is_secret_key
from kpx_mcp.errors import KpxError
from kpx_mcp.locating.patterns import (
    KEY_VALUE_RE,
    PEM_RE,
    clean_value,
    is_documentation_reference,
    is_placeholder,
    is_secret_file,
    is_secret_literal,
)
from kpx_mcp.locating.value_index import digest, value_index
from kpx_mcp.log import details
from kpx_mcp.storage.file_access import allowed_path, is_allowed
from kpx_mcp.storage.vault import vault

logger = logging.getLogger(__name__)
MAX_BYTES = 2_000_000
SKIPPED_DIRECTORIES = {"node_modules", ".git", ".venv", "venv", "__pycache__", "site-packages",
                       ".mypy_cache", ".pytest_cache", "dist-packages"}
SKIPPED_FILES = {".gitignore", ".ignore", ".DS_Store"}
CODE_EXTENSIONS = {".js", ".cjs", ".mjs", ".ts", ".tsx", ".jsx", ".py", ".go", ".rs", ".java",
                   ".c", ".h", ".cpp", ".rb", ".php", ".css", ".html", ".map", ".swift", ".kt"}
PROBLEMS = {"unvaulted", "partial", "broken-ref"}


def locate(paths: list[str] | str, recursive: bool = False, min_len: int = 8,
           only_problems: bool = False) -> dict:
    files = _expand([paths] if isinstance(paths, str) else paths, recursive)
    with vault() as kp:
        index = value_index(kp)
        results = [_locate_file(f, index, kp, min_len) for f in files]
    counts = dict(Counter(r["status"] for r in results))
    logger.info("locate", extra=details(target=f"{len(files)} files", counts=counts))
    return {"files": len(files), "summary": counts,
            "results": [r for r in results if not only_problems or r["status"] in PROBLEMS]}


def _expand(paths: list[str], recursive: bool) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        path = allowed_path(p)
        if path.is_dir():
            children = path.rglob("*") if recursive else path.iterdir()
            files += sorted(x for x in children if x.is_file() and x.name not in SKIPPED_FILES
                            and not SKIPPED_DIRECTORIES.intersection(x.relative_to(path).parts[:-1]))
        elif path.is_file():
            files.append(path)
        else:
            raise KpxError(f"not found: {path}")
    return files


def _locate_file(f: Path, index: dict[str, list[str]], kp: PyKeePass, min_len: int) -> dict:
    if not is_allowed(f):
        return {"file": str(f), "status": "skipped-not-allowed"}
    if f.stat().st_size > MAX_BYTES:
        return {"file": str(f), "status": "skipped-large"}
    data = f.read_bytes()
    if whole := index.get(digest(data)):
        return {"file": str(f), "status": "vaulted", "vault": whole}
    try:
        text = data.decode()
    except UnicodeDecodeError:
        return {"file": str(f), "status": "binary-unknown"}
    lines = text.splitlines()
    refs = _check_references(lines, kp)
    found, missing = _match_values(lines, index, min_len, is_code=f.suffix.lower() in CODE_EXTENSIONS)
    findings = {
        "unvaulted_value": not found and not refs and is_secret_file(f) and _is_bare_secret(lines, min_len),
        "found": found, "unvaulted_keys": missing, "refs": refs,
        "unvaulted_private_key": bool(PEM_RE.search(text)) and "PRIVATE KEY" in text,
    }
    return {"file": str(f), **{k: v for k, v in findings.items() if v}, "status": _status(findings)}


def _check_references(lines: list[str], kp: PyKeePass) -> list[dict]:
    refs = []
    for number, line in enumerate(lines, 1):
        for found in find_uris(line):
            uri = found[0]
            if is_documentation_reference(uri):
                continue
            try:
                locator, field = parse_ref(uri)
                read_field(find_entry(kp, locator), field)
                resolved = is_readable(found)
            except KpxError:
                resolved = False
            refs.append({"line": number, "ref": uri, "ok": resolved})
    return refs


def _match_values(lines: list[str], index: dict[str, list[str]], min_len: int,
                  is_code: bool) -> tuple[list[dict], list[dict]]:
    found, missing = [], []
    for number, line in enumerate(lines, 1):
        pair = KEY_VALUE_RE.match(line)
        key, value = (pair.group(1), clean_value(pair.group(2))) if pair else (None, line.strip())
        if len(value) < min_len or value.startswith("kp://") or (" " in value and not key):
            continue
        if stored := index.get(digest(value)):
            found.append({"line": number, **({"key": key} if key else {}), "vault": stored})
        elif key and not is_code and "." not in key and is_secret_key(key) and is_secret_literal(value):
            missing.append({"line": number, "key": key})
    return found, missing


def _is_bare_secret(lines: list[str], min_len: int) -> bool:
    body = [x.strip() for x in lines if x.strip()]
    return 1 <= len(body) <= 2 and all(len(x) >= min_len and not is_placeholder(x) for x in body)


def _status(findings: dict) -> str:
    if any(not ref["ok"] for ref in findings["refs"]):
        return "broken-ref"
    if findings["unvaulted_keys"] or findings["unvaulted_private_key"] or findings["unvaulted_value"]:
        return "partial" if findings["found"] else "unvaulted"
    return "vaulted" if findings["found"] else "no-secrets-detected"
