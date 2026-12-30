import json

import pytest
from support import SECRET, log_text

from kpx_mcp.config import load_config
from kpx_mcp.editing.changes import new_entry
from kpx_mcp.editing.entries import add_entry, delete, set_entry
from kpx_mcp.entries.scope import limited_to
from kpx_mcp.errors import KpxError
from kpx_mcp.importing.spec import import_spec
from kpx_mcp.injection.render import render_env
from kpx_mcp.locating.scan import locate
from kpx_mcp.lookup.hosts import host
from kpx_mcp.lookup.reading import get_entry, get_secret
from kpx_mcp.lookup.search import search
from kpx_mcp.storage.vault import vault

TITLES = ["Twin", "Twin", "Dev/Prod", "brace}x", "", "hash#1", " spaced ", """both 'and" quotes"""]


@pytest.fixture
def awkward(vault_env):
    with vault(write=True) as kp:
        group = kp.add_group(kp.root_group, "Web")
        for number, title in enumerate(TITLES):
            e = new_entry(kp, group, title)
            e.username, e.password = f"user{number}", f"password-{number}"
    return {e["username"]: e["ref"] for e in search()["entries"]}


def test_returned_references_read_change_and_delete_the_same_entry(awkward):
    assert len(set(awkward.values())) == len(TITLES)
    for number in range(len(TITLES)):
        ref = awkward[f"user{number}"]
        assert get_secret(ref)["value"] == f"password-{number}"
        assert get_secret(f"{ref}#username")["value"] == f"user{number}"
        assert get_secret(f"{ref.removeprefix('kp://{').removesuffix('}')}#username")["value"] == f"user{number}"
        set_entry(ref, url=f"https://{number}.example")
        assert get_entry(ref)["url"] == f"https://{number}.example"
    for number in range(len(TITLES)):
        delete(awkward[f"user{number}"], permanent=True)
        assert {e["username"] for e in search()["entries"]} == {f"user{n}" for n in range(number + 1, len(TITLES))}


def test_a_path_with_several_entries_is_refused_and_lists_them(awkward, tmp_path):
    before = load_config().db.read_bytes()
    spec = tmp_path / "spec.json"
    spec.write_text('{"entries": [{"path": "Web/Twin", "username": "x"}]}', encoding="utf-8")
    for attempt in (lambda: get_entry("Web/Twin"), lambda: get_secret("kp://{Web/Twin}"),
                    lambda: set_entry("Web/Twin", url="x"), lambda: delete("Web/Twin"),
                    lambda: render_env(str(tmp_path / "out"), template="X=kp://{Web/Twin}"),
                    lambda: import_spec(str(spec))):
        with pytest.raises(KpxError, match="2 entries") as error:
            attempt()
        for user in ("user0", "user1"):
            assert awkward[user].removeprefix("kp://{").removesuffix("}") in str(error.value)
    assert load_config().db.read_bytes() == before


def test_a_title_with_a_slash_is_found_by_its_path(awkward):
    assert get_entry("Web/Dev/Prod")["username"] == "user2"
    with pytest.raises(KpxError, match="already exists"):
        add_entry("Web/Dev/Prod")


def test_groups_with_the_same_name_are_not_guessed(vault_env):
    with vault(write=True) as kp:
        first, second = (kp.add_group(kp.root_group, "Same") for _ in range(2))
        new_entry(kp, first, "one")
        new_entry(kp, second, "two")
        identifiers = [f"uuid:{g.uuid.hex}" for g in (first, second)]
    assert get_entry("Same/one")["title"] == "one"
    for attempt in (lambda: delete("Same", group=True), lambda: add_entry("Same/new"),
                    lambda: add_entry("Same/Deeper/new"), lambda: set_entry("Same/one", move_to="Same"),
                    lambda: search(group="Same")):
        with pytest.raises(KpxError, match="2 groups") as error:
            attempt()
        assert all(identifier in str(error.value) for identifier in identifiers)
    delete(identifiers[1], group=True)
    assert [e["title"] for e in search()["entries"]] == ["one"]


def test_entries_outside_the_groups_do_not_make_a_path_ambiguous(vault_env):
    with vault(write=True) as kp:
        slash = kp.add_group(kp.root_group, "Work/Box")
        nested = kp.add_group(kp.add_group(kp.root_group, "Work"), "Box")
        hidden, shown = new_entry(kp, slash, "x"), new_entry(kp, nested, "x")
        hidden_id, shown_id = hidden.uuid.hex, shown.uuid.hex
    with pytest.raises(KpxError, match="2 entries"):
        get_entry("Work/Box/x")
    with limited_to(("Other",)), pytest.raises(KpxError, match="entry not found") as error:
        get_entry("Work/Box/x")
    assert hidden_id not in str(error.value) and shown_id not in str(error.value)


def test_quotes_in_title_and_username(vault_env, tmp_path):
    title, username = """it's "both\"""", """o'neil "x\""""
    added = add_entry(f"Q/{title}", username=username, password="p" * 10)
    assert (added["title"], added["username"]) == (title, username)
    with pytest.raises(KpxError, match="already exists"):
        add_entry(f"Q/{title}", username=username)
    assert get_entry(f"Q/{title}")["username"] == username


def test_host_logins_carry_the_unique_reference(vault_env):
    added = add_entry("AMS/Box/SSH", password="p" * 10, url="ssh://192.0.2.1")
    assert host("192.0.2.1")["hosts"][0]["logins"][0]["ref"] == added["ref"] == f"kp://{{uuid:{added['uuid']}}}"


@pytest.fixture
def fields(vault_env):
    return add_entry("A/k", password=SECRET, attributes={"金鑰": "v-cjk", "API Key": "v-space", "API": "v-short",
                                                         "API_KEY": "v-plain"})


@pytest.mark.parametrize(("template", "expected"), [
    ("kp://{A/k}#金鑰", "v-cjk"), ("kp://{A/k}#{金鑰}", "v-cjk"), ("kp://{A/k}#{API Key}", "v-space"),
    ("kp://{A/k}#API_KEY", "v-plain"), ("kp://A/k#API_KEY", "v-plain"), ("kp://{A/k}#API end", "v-short end"),
    ('"kp://{A/k}#{API Key}",', '"v-space",'), ("no reference: kp:// here", "no reference: kp:// here")])
def test_field_names_in_templates(fields, tmp_path, template, expected):
    out = tmp_path / "out"
    render_env(str(out), template=template)
    assert out.read_text(encoding="utf-8") == expected


@pytest.mark.parametrize("template", [
    "X=kp://{A/k}#", "X=kp://{A/k}# comment", "X=kp://{A/k}#{API Key", "X=kp://{A/k}#{}", "X=kp://{A/k",
    "X=kp://{A/k}#API Key", "X=kp://{A/k}#API金鑰", "X=kp://{A/k}#!"])
def test_unreadable_references_write_nothing(fields, tmp_path, template):
    out = tmp_path / "out"
    with pytest.raises(KpxError) as error:
        render_env(str(out), template=f"OK=kp://{{A/k}}#API_KEY\n{template}\n")
    assert not out.exists()
    assert SECRET not in str(error.value) + log_text(tmp_path)


def test_single_references_with_awkward_fields(fields):
    assert get_secret("kp://{A/k}#{API Key}")["value"] == "v-space"
    assert get_secret("kp://A/k#金鑰")["value"] == "v-cjk"
    for ref in ("kp://{A/k}#", "kp://{A/k}x", "kp://{A/k", "kp://{A/k}#{API Key"):
        with pytest.raises(KpxError, match="cannot read the reference"):
            get_secret(ref)


def test_locate_understands_the_same_references(fields, tmp_path):
    source = tmp_path / "a.env"
    source.write_text(f"A={fields['ref']}#{{API Key}}\nB=kp://{{A/k}}#金鑰\nC=kp://{{A/k}}#{{\n", encoding="utf-8")
    assert [ref["ok"] for ref in locate([str(source)])["results"][0]["refs"]] == [True, True, False]


def test_a_group_identifier_works_as_a_parent(vault_env, tmp_path):
    with vault(write=True) as kp:
        group = [kp.add_group(kp.root_group, "Same") for _ in range(2)][1]
        identifier = f"uuid:{group.uuid.hex}"
    added = add_entry(f"{identifier}/one")
    assert added["path"] == "Same/one"
    with pytest.raises(KpxError, match="already exists"):
        add_entry(f"{identifier}/one")
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"entries": [{"path": f"{identifier}/one", "username": "x"}]}), encoding="utf-8")
    assert import_spec(str(spec))["counts"] == {"updated": 1}
    assert get_entry(added["ref"])["username"] == "x"
