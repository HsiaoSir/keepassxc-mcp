import re

from kpx_mcp.entries.otp import LEGACY_SEED

_SECRET_WORDS = {"pass", "password", "passwd", "passphrase", "pwd", "pw", "secret", "token",
                 "key", "apikey", "pat", "cred", "creds", "credential", "credentials", "auth",
                 "webhook", "community", "psk"}
_NON_SECRET_KEYS = {"keyusage", "extendedkeyusage", "authoritykeyidentifier", "subjectkeyidentifier",
                    "keytype", "keysize", "keylength", "keyalgorithm", "publickey", "keyid",
                    "keywords", "keyfile", "passwordfile", "tokenurl", "authurl", "authtype",
                    "authmethod", "authprotocol", "authmode", "keyboard"}


def is_secret_key(name: str) -> bool:
    if re.sub(r"[_.\-]", "", name).lower() in _NON_SECRET_KEYS:
        return False
    parts = re.split(r"[_.\-]+|(?<=[a-z])(?=[A-Z])", name)
    return any(x.lower() in _SECRET_WORDS for x in parts if x)


def is_secret_name(name: str) -> bool:
    return name == LEGACY_SEED or is_secret_key(re.sub(r"\s+", "_", name))
