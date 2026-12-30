from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar

_allowed_groups: ContextVar[tuple[str, ...]] = ContextVar("allowed_groups", default=())


@contextmanager
def limited_to(groups: tuple[str, ...]) -> Generator[None]:
    token = _allowed_groups.set(groups)
    try:
        yield
    finally:
        _allowed_groups.reset(token)


def is_limited() -> bool:
    return bool(_allowed_groups.get())


def in_scope(group: str) -> bool:
    allowed = _allowed_groups.get()
    return not allowed or any(group == path or group.startswith(f"{path}/") for path in allowed)
