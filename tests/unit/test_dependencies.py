import ast
from pathlib import Path

import pytest

import kpx_mcp

PACKAGE = Path(kpx_mcp.__file__).parent
FOUNDATION = {"errors", "settings_file", "config", "log"}
FEATURES = {"lookup", "editing", "importing", "locating", "injection"}
SHARED = FOUNDATION | {"entries", "storage", "integrations"}
ALLOWED = {
    "errors": set(),
    "settings_file": {"errors"},
    "config": {"errors", "settings_file"},
    "log": {"config", "errors"},
    "entries": {"errors"},
    "integrations": {"errors", "log"},
    "storage": FOUNDATION | {"entries", "integrations"},
    "lookup": SHARED,
    "editing": SHARED,
    "importing": SHARED | {"editing", "lookup"},
    "locating": SHARED,
    "injection": SHARED,
    "cli": SHARED | FEATURES,
    "mcp_parameters": set(),
    "mcp_server": SHARED | FEATURES | {"mcp_parameters"},
}


def component(path: Path) -> str:
    return path.relative_to(PACKAGE).parts[0].removesuffix(".py")


def imported_components(source: str) -> set[str]:
    modules = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports hide the dependency direction"
            modules.add(node.module)
        elif isinstance(node, ast.Import):
            modules |= {alias.name for alias in node.names}
    return {m.split(".")[1] for m in modules if m.startswith("kpx_mcp.")}


@pytest.mark.parametrize("path", sorted(p for p in PACKAGE.rglob("*.py") if p.name != "__init__.py"),
                         ids=lambda p: str(p.relative_to(PACKAGE)))
def test_dependency_direction(path):
    own = component(path)
    forbidden = imported_components(path.read_text(encoding="utf-8")) - ALLOWED[own] - {own}
    assert not forbidden, f"{own} must not import {sorted(forbidden)}"


def test_forbidden_import_is_detected():
    assert imported_components("from kpx_mcp.storage.vault import vault") - ALLOWED["entries"] == {"storage"}


def test_attributes_never_go_through_pykeepass_which_builds_xpath_from_their_names():
    unsafe = {"custom_properties", "get_custom_property", "set_custom_property", "delete_custom_property",
              "is_custom_property_protected"}
    found = {f"{path.relative_to(PACKAGE)}: {node.attr}" for path in PACKAGE.rglob("*.py")
             for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
             if isinstance(node, ast.Attribute) and node.attr in unsafe}
    assert not found
