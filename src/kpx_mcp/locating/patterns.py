import re
from pathlib import Path

from kpx_mcp.entries.references import KP_URI_RE

_SECRET_WORDS = {"pass", "password", "passwd", "passphrase", "pwd", "pw", "secret", "token",
                 "key", "apikey", "pat", "cred", "creds", "credential", "credentials", "auth",
                 "webhook", "community", "psk"}
_PLACEHOLDER_RE = re.compile(r"\.\.\.|…|<[^>]*>|^x{3,}$|changeme|change[_-]me|your[_-]|example|placeholder"
                              r"|^__[A-Za-z0-9_]+__$|^@@.*@@$|^%[A-Z0-9_]+%$|\$\(|\$\{|\s|[^\x21-\x7e]", re.I)
_NON_SECRET_KEYS = {"keyusage", "extendedkeyusage", "authoritykeyidentifier", "subjectkeyidentifier",
                    "keytype", "keysize", "keylength", "keyalgorithm", "publickey", "keyid",
                    "keywords", "keyfile", "passwordfile", "tokenurl", "authurl", "authtype",
                    "authmethod", "authprotocol", "authmode", "keyboard"}


def is_secret_key(name: str) -> bool:
    if re.sub(r"[_.\-]", "", name).lower() in _NON_SECRET_KEYS:
        return False
    parts = re.split(r"[_.\-]+|(?<=[a-z])(?=[A-Z])", name)
    return any(x.lower() in _SECRET_WORDS for x in parts if x)


def clean_value(v: str) -> str:
    v = v.strip()
    v = re.sub(r"^&\S+\s+", "", v)
    m = re.match(r"""^(["'])(.*?)\1\s*(?:#.*)?$""", v)
    if m:
        return m.group(2)
    v = re.sub(r"\s+#.*$", "", v)
    return _unquote(v)


KEY_VALUE_RE = re.compile(r"""^\s*(?:export\s+)?["']?([A-Za-z_][A-Za-z0-9_.\-]*)["']?\s*[:=]\s*(.+?)\s*,?\s*$""")
PEM_RE = re.compile(r"-----BEGIN [A-Z0-9 ]+-----")


def _unquote(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'`":
        v = v[1:-1]
    return v


def is_placeholder(value: str) -> bool:
    return bool(_PLACEHOLDER_RE.search(value))


def is_secret_literal(value: str) -> bool:
    return not (value.startswith(("$", "*", "<", "/", "~", "./", "http", "{", "["))
                or KP_URI_RE.search(value) or is_placeholder(value))


def is_documentation_reference(uri: str) -> bool:
    return "<" in uri or "`" in uri or "群組" in uri or uri.rstrip("/") == "kp:"


def is_secret_file(path: Path) -> bool:
    return path.name in (".pw", ".pass") or any(is_secret_key(x) for x in (path.stem, *path.parent.parts[-2:]))
