import secrets
import string

from kpx_mcp.errors import KpxError


def generate_password(length: int = 32, symbols: bool = True) -> str:
    if length < 8:
        raise KpxError("password length must be at least 8")
    alphabet = string.ascii_letters + string.digits + ("!@#$%^&*-_=+.,:;?" if symbols else "")
    classes = [string.ascii_lowercase, string.ascii_uppercase, string.digits]
    if symbols:
        classes.append("!@#$%^&*-_=+.,:;?")
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(length))
        if all(any(ch in cl for ch in pw) for cl in classes):
            return pw
