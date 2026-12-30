import re
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from kpx_mcp.errors import KpxError

FORMATS = ("raw", "shell", "dotenv")
_HARMLESS = re.compile(r"[A-Za-z0-9_@%+=:,./-]*")
_ASSIGNMENT = re.compile(r"\s*(?:export\s+)?[A-Za-z_][A-Za-z0-9_]*=")
_DOTENV_UNSAFE = re.compile(r"['\\$\x00-\x1f\x7f]")
_ENV_FILE = re.compile(r"(?:.*\.env|\.env\..*)", re.I | re.S)


@dataclass(frozen=True)
class Replacement:
    start: int
    end: int
    value: str


def line_number(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def fill(template: str, replacements: list[Replacement], format: str | None, target: Path) -> str:
    if format not in (None, *FORMATS):
        raise KpxError(f"format must be one of {', '.join(FORMATS)}")
    if format in ("shell", "dotenv"):
        return _fill_assignments(template, replacements, _quote_shell if format == "shell" else _quote_dotenv)
    if format is None and _ENV_FILE.fullmatch(target.name):
        _require_harmless(template, replacements)
    return _insert(template, replacements, 0, len(template))


def _require_harmless(template: str, replacements: list[Replacement]) -> None:
    for r in replacements:
        if not _HARMLESS.fullmatch(r.value):
            number = line_number(template, r.start)
            raise KpxError(f"line {number}: the value has characters that a shell could run or a "
                           "reader could change; choose the format shell or dotenv, or raw to insert it as it is")


def _insert(template: str, replacements: list[Replacement], start: int, end: int) -> str:
    parts = []
    for r in replacements:
        parts += [template[start:r.start], r.value]
        start = r.end
    return "".join([*parts, template[start:end]])


def _fill_assignments(template: str, replacements: list[Replacement], quote: Callable[[str], str]) -> str:
    output, start, pending = [], 0, deque(replacements)
    for line in template.split("\n"):
        end = start + len(line)
        inside = []
        while pending and pending[0].start < end:
            inside.append(pending.popleft())
        output.append(_assignment(template, start, start + len(line.rstrip()), inside, quote) if inside else line)
        start = end + 1
    return "\n".join(output)


def _assignment(template: str, start: int, end: int, inside: list[Replacement], quote: Callable[[str], str]) -> str:
    number = line_number(template, start)
    name = _ASSIGNMENT.match(template, start, end)
    if name is None or name.end() > inside[0].start:
        raise KpxError(f"line {number}: this format needs NAME=reference on a line of its own")
    first, last = name.end(), end
    if last - first >= 2 and template[first] == template[last - 1] and template[first] in "'\"":
        first, last = first + 1, last - 1
    around = _insert(template, [Replacement(r.start, r.end, "") for r in inside], first, last)
    if not _HARMLESS.fullmatch(around):
        raise KpxError(f"line {number}: next to a reference, this format allows only letters, digits "
                       "and _@%+=:,./-")
    try:
        return name[0] + quote(_insert(template, inside, first, last))
    except ValueError:
        raise KpxError(f"line {number}: readers of dotenv files disagree on a character in this value; "
                       "use kpx run instead, or the format shell for a file that a shell reads") from None


def _quote_shell(value: str) -> str:
    return "'" + value.replace("'", "'\\''") + "'"


def _quote_dotenv(value: str) -> str:
    if _DOTENV_UNSAFE.search(value):
        raise ValueError
    return f"'{value}'"
