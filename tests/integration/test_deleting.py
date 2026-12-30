import pytest
from pykeepass import PyKeePass

from kpx_mcp.editing.entries import add_entry, delete
from kpx_mcp.errors import KpxError
from kpx_mcp.lookup.reading import get_entry


def test_failed_recycling_keeps_the_entry(vault_env, monkeypatch):
    add_entry("D/x", password="p" * 10)

    def fail(*_):
        raise RuntimeError

    monkeypatch.setattr(PyKeePass, "trash_entry", fail)
    with pytest.raises(RuntimeError):
        delete("D/x")
    assert get_entry("D/x")["path"] == "D/x"


def test_recycle_bin_is_only_removed_when_permanent(vault_env):
    add_entry("D/x", password="p" * 10)
    delete("D/x")
    with pytest.raises(KpxError, match="pass permanent"):
        delete("Recycle Bin", group=True)
    assert get_entry("Recycle Bin/x")["path"] == "Recycle Bin/x"
    assert delete("Recycle Bin/x", permanent=True)["deleted"] == [{"path": "Recycle Bin/x", "result": "deleted"}]
