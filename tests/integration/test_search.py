import json

from support import SECRET

from kpx_mcp.editing.entries import add_entry
from kpx_mcp.lookup.hosts import host
from kpx_mcp.lookup.reading import get_entry, get_secret
from kpx_mcp.lookup.search import search


def test_username_reference_never_reveals_a_password(vault_env):
    victim = add_entry("Shared/root", username="root", password=SECRET)
    reference = "{REF:P@I:" + victim["uuid"].upper() + "}"
    add_entry("AMS/Box/SSH", username=reference, password="p" * 10, url="ssh://10.0.0.1")
    add_entry("AMS/Box/Hop", username="{REF:U@I:" + get_entry("AMS/Box/SSH")["uuid"].upper() + "}", password="p" * 10)
    for shown in (search("Box"), host("10.0.0.1"), host("box"), get_entry("AMS/Box/SSH"), get_entry("AMS/Box/Hop")):
        assert SECRET not in json.dumps(shown)


def test_words_match_across_fields_and_exact_phrase_ranks_first(vault_env):
    add_entry("LON/HOST-1/SSH root", username="root", password="p" * 10)
    add_entry("OST/HOST-1/SSH root", username="root", password="p" * 10, notes="primary")
    add_entry("Docs/OST root HOST", username="x", password="p" * 10, notes="ost host root")
    result = search("ost host root")
    assert [e["path"] for e in result["entries"]] == ["Docs/OST root HOST", "OST/HOST-1/SSH root",
                                                      "LON/HOST-1/SSH root"]
    assert result["count"] == result["total"] == 3
    limited = search("root", limit=1)
    assert limited["count"] == 1 and limited["total"] == 3
    assert get_secret(search("ost primary")["entries"][0]["ref"])["path"] == "OST/HOST-1/SSH root"
