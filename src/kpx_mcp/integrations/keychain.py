from pathlib import Path

from kpx_mcp.errors import KpxError

SERVICE = "kpx"


def read_password(db: Path) -> str | None:
    import keyring
    from keyring.errors import KeyringError, NoKeyringError

    try:
        return keyring.get_password(SERVICE, _account(db))
    except NoKeyringError:
        return None
    except KeyringError as error:
        raise _unavailable(error) from None


def save_password(db: Path, password: str) -> None:
    import keyring
    from keyring.errors import KeyringError

    try:
        keyring.set_password(SERVICE, _account(db), password)
    except KeyringError as error:
        raise _unavailable(error) from None


def delete_password(db: Path) -> bool:
    import keyring
    from keyring.errors import KeyringError, PasswordDeleteError

    try:
        keyring.delete_password(SERVICE, _account(db))
    except PasswordDeleteError:
        return False
    except KeyringError as error:
        raise _unavailable(error) from None
    return True


def _account(db: Path) -> str:
    return str(db.resolve())


def _unavailable(error: Exception) -> KpxError:
    return KpxError(f"system keychain is not available ({type(error).__name__}); set KPX_PASSWORD instead")
