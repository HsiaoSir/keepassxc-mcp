import json
from pathlib import Path

import pyotp
import pytest
from support import SECRET, is_private, log_text

from kpx_mcp.editing.entries import add_entry, delete, set_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.lookup.reading import get_entry, get_secret, totp
from kpx_mcp.lookup.search import search


def test_add_search_get_secret(vault_env):
    e = add_entry("Cloud/AWS/prod", username="admin", password=SECRET,
                       url="https://aws.example", tags=["cloud", "prod"],
                       attributes={"account_id": "123", "api_key": "AKIA-xyz"},
                       protected=["api_key"])
    assert e["path"] == "Cloud/AWS/prod"
    assert e["tags"] == ["cloud", "prod"]
    assert e["attributes"] == ["account_id", "api_key"]

    s = search("aws")
    assert s["count"] == 1 and SECRET not in json.dumps(s)
    assert search(tag="prod")["count"] == 1
    assert search("^pro", regex=True)["count"] == 1
    assert search(SECRET)["count"] == 0

    d = get_entry("Cloud/AWS/prod")
    assert d["password"] == "********" and d["attributes"]["api_key"] == "********"
    assert d["attributes"]["account_id"] == "123"
    assert get_entry(f"uuid:{e['uuid']}", reveal=True)["password"] == SECRET

    assert get_secret("Cloud/AWS/prod")["value"] == SECRET
    assert get_secret("kp://Cloud/AWS/prod#api_key")["value"] == "AKIA-xyz"
    assert get_secret("Cloud/AWS/prod", "username")["value"] == "admin"

    with pytest.raises(KpxError):
        add_entry("Cloud/AWS/prod")
    with pytest.raises(KpxError):
        get_secret("Cloud/AWS/missing")
    assert SECRET not in log_text(vault_env) and "AKIA-xyz" not in log_text(vault_env)


def test_generated_password_and_set(vault_env):
    add_entry("Svc/a", generate=40)
    pw = get_secret("Svc/a")["value"]
    assert len(pw) == 40
    r = set_entry("Svc/a", generate=24, add_tags=["rotated"], attributes={"env": "prod"})
    assert r["backup"] is None
    assert set(r["updated"][0]["changed"]) >= {"password", "tags", "attr:env"}
    new = get_secret("Svc/a")["value"]
    assert len(new) == 24 and new != pw
    r = set_entry("Svc/a", delete_attributes=["env"], remove_tags=["rotated"], move_to="Moved")
    assert get_entry("Moved/a")["attributes"] == {} and get_entry("Moved/a")["tags"] == []


def test_bulk_set_backs_up(vault_env):
    add_entry("B/one", password="x" * 10)
    add_entry("B/two", password="y" * 10)
    r = set_entry(["B/one", "B/two"], add_tags=["bulk"])
    assert r["backup"] and Path(r["backup"]).exists() and is_private(r["backup"])
    assert search(tag="bulk")["count"] == 2
    with pytest.raises(KpxError):
        set_entry(["B/one", "B/nope"], add_tags=["half"])
    assert search(tag="half")["count"] == 0


def test_delete_recycle_and_permanent(vault_env):
    add_entry("D/x", password="p" * 10)
    r = delete("D/x")
    assert r["deleted"][0]["result"] == "recycled" and Path(r["backup"]).exists()
    assert search("x")["count"] == 0
    add_entry("D/y", password="p" * 10)
    r = delete(["D/y"], permanent=True)
    assert r["deleted"][0]["result"] == "deleted"
    r = delete("D", group=True)
    assert r["deleted"][0]["path"] == "D"
    assert len(list((vault_env / "v" / "backups").glob("*.kdbx"))) == 3


def test_totp(vault_env):
    seed = pyotp.random_base32()
    add_entry("T/site", password="p" * 10, otp=seed)
    r = totp("T/site")
    assert r["code"] == pyotp.TOTP(seed).now() or r["seconds_remaining"] >= 29
    uri = pyotp.TOTP(seed, digits=8).provisioning_uri("me", issuer_name="Ex")
    add_entry("T/uri", password="p" * 10, otp=uri)
    assert len(totp("T/uri")["code"]) == 8
    with pytest.raises(KpxError):
        totp("T/nope")
