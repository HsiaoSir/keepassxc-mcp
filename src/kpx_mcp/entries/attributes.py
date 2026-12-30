from collections.abc import Iterator
from typing import Any

from pykeepass.entry import Entry, reserved_keys

from kpx_mcp.errors import KpxError

OTP = "otp"


def _stored(e: Entry) -> Iterator[tuple[str, Any, Any]]:
    for field in e._element.findall("String"):
        name = field.findtext("Key")
        value = field.find("Value")
        if name and value is not None and name not in reserved_keys and name != OTP:
            yield name, field, value


def _value_of(e: Entry, name: str) -> Any:
    return next((value for stored, _, value in _stored(e) if stored == name), None)


def attributes(e: Entry) -> dict[str, str]:
    found: dict[str, str] = {}
    for name, _, value in _stored(e):
        found.setdefault(name, value.text or "")
    return dict(sorted(found.items()))


def protected_names(e: Entry) -> set[str]:
    names: dict[str, bool] = {}
    for name, _, value in _stored(e):
        names.setdefault(name, value.get("Protected", "False") == "True")
    return {name for name, protected in names.items() if protected}


def public_attributes(e: Entry) -> dict[str, str]:
    hidden = protected_names(e)
    return {name: value for name, value in attributes(e).items() if name not in hidden}


def set_attribute(e: Entry, name: str, text: str, protect: bool) -> None:
    if not name or name in reserved_keys or name == OTP:
        raise KpxError(f"'{name}' is a standard field, not a custom attribute")
    value = _value_of(e, name)
    if value is None:
        field = e._element.makeelement("String")
        key = field.makeelement("Key")
        value = field.makeelement("Value")
        key.text = name
        field.extend([key, value])
        e._element.append(field)
    value.text = text
    value.set("Protected", str(protect))


def delete_attribute(e: Entry, name: str) -> None:
    for stored, field, _ in list(_stored(e)):
        if stored == name:
            e._element.remove(field)
