class KpxError(Exception):
    pass


def describe_error(error: BaseException) -> str:
    if isinstance(error, KpxError):
        return str(error)
    if isinstance(error, FileNotFoundError):
        return f"file not found: {error.filename}"
    if isinstance(error, OSError):
        return f"{error.strerror or type(error).__name__}: {error.filename}"
    return f"unexpected {type(error).__name__}, see the operation log"
