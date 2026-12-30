import json
from pathlib import Path
from typing import TypedDict, cast

from kpx_mcp.errors import KpxError

SETTINGS = {
    "database": "the KeePassXC database",
    "keyfile": "the key file that unlocks it",
    "backup_dir": "the folder for backups",
    "host_skip_groups": "groups that the host lookup leaves out",
}
_REFUSED = {
    "password": "it must not hold a password; use kpx login",
    "mcp_": "permissions can only be set in the environment of the MCP server",
}


def settings_path() -> Path:
    return Path.home() / ".config" / "kpx" / "config.json"


class Settings(TypedDict, total=False):
    database: Path
    keyfile: Path
    backup_dir: Path
    host_skip_groups: tuple[str, ...]


def read_settings() -> Settings:
    file = settings_path()
    try:
        text = file.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError) as error:
        raise _broken(f"cannot be read ({type(error).__name__})") from None
    try:
        stored = json.loads(text, object_pairs_hook=_without_repeats)
    except json.JSONDecodeError as error:
        raise _broken(f"is not valid JSON: line {error.lineno} column {error.colno}") from None
    if not isinstance(stored, dict):
        raise _broken("must hold one JSON object")
    return cast(Settings, {name: _checked(name, value) for name, value in stored.items()})


def _without_repeats(pairs: list[tuple[str, object]]) -> dict[str, object]:
    stored = dict(pairs)
    if len(stored) != len(pairs):
        raise _broken("names a setting twice")
    return stored


def _checked(name: str, value: object) -> Path | tuple[str, ...]:
    if name not in SETTINGS:
        plain = name.lower().removeprefix("kpx_")
        for start, reason in _REFUSED.items():
            if plain.startswith(start):
                raise _broken(f"has the setting {name!r}: {reason}")
        raise _broken(f"has an unknown setting {name!r}; known are {', '.join(SETTINGS)}")
    if name == "host_skip_groups":
        groups = value if isinstance(value, list) else [None]
        paths = tuple(group.strip("/ ") for group in groups if isinstance(group, str))
        if len(paths) != len(groups) or not all(paths):
            raise _broken(f"needs a list of group paths for {name!r}")
        return paths
    path = Path(value).expanduser() if isinstance(value, str) and value else None
    if path is None or not path.is_absolute():
        raise _broken(f"needs an absolute path for {name!r}")
    return path


def _broken(problem: str) -> KpxError:
    return KpxError(f"the settings file {settings_path()} {problem}. Correct it, or delete it and run kpx config")
