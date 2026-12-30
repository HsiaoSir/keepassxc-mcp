import re

from pykeepass.entry import Entry

from kpx_mcp.entries.attributes import attributes, public_attributes
from kpx_mcp.entries.description import summary
from kpx_mcp.entries.recycle_bin import visible_entries
from kpx_mcp.entries.references import entry_path, find_group
from kpx_mcp.errors import KpxError
from kpx_mcp.storage.vault import vault


def search(query: str = "", group: str | None = None, tag: str | None = None,
           regex: bool = False, limit: int = 100) -> dict:
    phrase, words = _patterns(query, regex)
    with vault() as kp:
        root = find_group(kp, group) if group else None
        entries = kp.find_entries(group=root) if root else kp.entries
        exact: list[Entry] = []
        word_starts: list[Entry] = []
        partial: list[Entry] = []
        for e in visible_entries(kp, entries):
            if tag and tag.lower() not in [t.lower() for t in e.tags]:
                continue
            texts = _searchable_texts(e)
            if any(phrase.search(text) for text in texts):
                exact.append(e)
            elif words and all(any(word.search(text) for text in texts) for word in words):
                at_start = all(any(_starts_word(word, text) for text in texts) for word in words)
                (word_starts if at_start else partial).append(e)
        matches = exact + word_starts + partial
        shown = [summary(e) for e in matches[:max(limit, 0)]]
    return {"count": len(shown), "total": len(matches), "entries": shown}


def _patterns(query: str, regex: bool) -> tuple[re.Pattern, list[re.Pattern]]:
    if regex:
        try:
            return re.compile(query, re.I), []
        except re.error as error:
            raise KpxError(f"bad regex: {error}") from None
    words = query.split()
    return (re.compile(re.escape(query), re.I),
            [re.compile(re.escape(word), re.I) for word in words] if len(words) > 1 else [])


def _starts_word(word: re.Pattern, text: str) -> bool:
    return any(m.start() == 0 or not text[m.start() - 1].isalnum() for m in word.finditer(text))


def _searchable_texts(e: Entry) -> list[str]:
    texts = [e.title, e.username, e.url, e.notes, entry_path(e), *e.tags,
             *attributes(e), *public_attributes(e).values()]
    return [text for text in texts if text]
