import json
import re
from pathlib import Path
from typing import Any

from kpx_mcp.errors import KpxError
from kpx_mcp.storage.file_access import allowed_path

type Texts = dict[tuple[Path, str], str]


def read_text(path: Path, encoding: str) -> str:
    try:
        return path.read_text(encoding=encoding)
    except UnicodeError as error:
        where = f" at byte {error.start}" if isinstance(error, UnicodeDecodeError) else ""
        raise KpxError(f"{path.name} is not valid {encoding}{where}; nothing was imported. Save it as UTF-8, or name "
                       'the encoding of a source file with "encoding"') from None
    except (LookupError, TypeError):
        raise KpxError(f"unknown text encoding {encoding!r}") from None


def spec_file(spec: dict, loc: dict) -> Path:
    f = loc.get("file") or spec.get("file")
    if not f:
        raise KpxError("locator has no file")
    p = Path(f).expanduser()
    if not p.is_absolute():
        p = Path(spec.get("base", ".")).expanduser() / p
    return allowed_path(p)


def resolve_locator(spec: dict, loc: Any, cache: Texts) -> str:
    v = _resolve_locator(spec, loc, cache)
    if isinstance(loc, dict) and loc.get("strip"):
        v = v.strip()
    return v


def _resolve_locator(spec: dict, loc: Any, cache: Texts) -> str:
    if loc is None:
        return ""
    if isinstance(loc, str):
        return loc
    if "literal" in loc:
        return str(loc["literal"])
    p = spec_file(spec, loc)
    encoding = loc.get("encoding") or spec.get("encoding") or "utf-8"
    if (p, encoding) not in cache:
        if not p.is_file():
            raise KpxError(f"file not found: {p}")
        cache[p, encoding] = read_text(p, encoding)
    text = cache[p, encoding]
    where = p.name
    if loc.get("whole"):
        return text
    if "json" in loc:
        try:
            cur: Any = json.loads(text)
            for part in str(loc["json"]).split("."):
                cur = cur[int(part)] if isinstance(cur, list) else cur[part]
        except (ValueError, KeyError, IndexError, TypeError):
            raise KpxError(f"{where}: no JSON key {loc['json']}") from None
        return cur if isinstance(cur, str) else json.dumps(cur)
    if "env" in loc:
        for raw in text.splitlines():
            s = raw.strip()
            if s.startswith("export "):
                s = s[7:].lstrip()
            if s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            if k.strip() == loc["env"]:
                v = v.strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                    v = v[1:-1]
                return v
        raise KpxError(f"{where}: no {loc['env']}=")
    lines = text.splitlines()
    if "lines" in loc:
        a, b = loc["lines"]
        if not (1 <= a <= b <= len(lines)):
            raise KpxError(f"{where}: bad line range {a}-{b}")
        block = "\n".join(lines[a - 1:b]) + "\n"
        if loc.get("contains") and loc["contains"] not in block:
            raise KpxError(f"{where}:{a}-{b} does not contain anchor {loc['contains']!r}")
        return block
    n: int | None = loc.get("line")
    if not n or not (1 <= n <= len(lines)):
        raise KpxError(f"{where}: bad line {n}")
    line = lines[n - 1]
    where = f"{p.name}:{n}"
    if loc.get("contains") and loc["contains"] not in line:
        raise KpxError(f"{where} does not contain anchor {loc['contains']!r} (file changed?)")
    if "code" in loc:
        spans: list[str] = re.findall(r"`([^`]+)`", line)
        span: int = loc["code"]
        if not (1 <= span <= len(spans)):
            raise KpxError(f"{where}: no code span #{span}")
        return spans[span - 1]
    if "cell" in loc:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        cell: int = loc["cell"]
        if not (1 <= cell <= len(cells)):
            raise KpxError(f"{where}: no cell #{cell}")
        return cells[cell - 1].replace("**", "").strip().strip("`")
    if "after" in loc:
        i = line.find(loc["after"])
        if i < 0:
            raise KpxError(f"{where}: anchor {loc['after']!r} not found")
        rest = line[i + len(loc["after"]):]
        until = loc.get("until", "`")
        j = rest.find(until) if until else len(rest)
        return rest if j < 0 else rest[:j]
    if "regex" in loc:
        m = re.search(loc["regex"], line)
        if not m:
            raise KpxError(f"{where}: regex did not match")
        value: str | None = m.group(1)
        return value or ""
    raise KpxError(f"{where}: locator needs code, cell, after or regex")
