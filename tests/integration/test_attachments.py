import pytest
from support import is_private

from kpx_mcp.editing.attachments import attachment_export, attachment_import
from kpx_mcp.editing.entries import add_entry, delete
from kpx_mcp.errors import KpxError
from kpx_mcp.lookup.reading import get_entry
from kpx_mcp.storage.vault import vault


def test_attachments(vault_env, tmp_path):
    src = tmp_path / "cert.pem"
    src.write_bytes(b"-----BEGIN CERT-----\nabc\n")
    add_entry("A/e", password="p" * 10)
    r = attachment_import("A/e", str(src))
    assert r["attachment"] == "cert.pem"
    with pytest.raises(KpxError):
        attachment_import("A/e", str(src))
    attachment_import("A/e", str(src), replace=True)
    out = tmp_path / "out"
    out.mkdir()
    r = attachment_export("A/e", str(out))
    assert (out / "cert.pem").read_bytes() == src.read_bytes()
    assert is_private(out / "cert.pem")
    with pytest.raises(KpxError):
        attachment_export("A/e", str(out))
    assert get_entry("A/e")["attachments"] == [{"name": "cert.pem", "size": src.stat().st_size}]
    add_entry("A/f", password="p" * 10)
    attachment_import("A/f", str(src), name="other.pem")
    delete("A/f", permanent=True)
    with vault() as kp:
        used = {int(r) for r in kp.tree.xpath("//Binary/Value/@Ref")}
        assert used == set(range(len(kp.binaries)))
        assert len(kp.binaries) == 2
