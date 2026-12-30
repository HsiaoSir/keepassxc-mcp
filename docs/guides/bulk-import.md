# Bulk import

`kpx import spec.json [--dry-run]`, or `kp_import_spec` over MCP, where the spec and every file it names must be in a directory of `KPX_MCP_FILE_DIRS`.

The spec says where each value is in existing files, not the value itself, so the spec holds no secrets.

```json
{
  "base": "/dir",
  "file": "default.md",
  "entries": [
    {
      "path": "Group/Title",
      "username": "admin",
      "password": {"line": 12, "code": 1, "contains": "admin"},
      "attributes": {"API_KEY": {"file": ".env", "env": "API_KEY"}},
      "protected": ["API_KEY"],
      "attachments": [{"file": "keys/id_ed25519"}],
      "expires": "2027-01-31",
      "tags": ["ai-ok"]
    }
  ]
}
```

## Locators

A plain string is a literal that is not secret. An object points to a value:

| Locator | Value |
|---|---|
| `{"line": N, "code": k}` | Code span k on line N |
| `{"line": N, "cell": k}` | Table cell k on line N, without backticks and `**` |
| `{"line": N, "after": "x", "until": "y"}` | Text between two anchors on line N |
| `{"line": N, "regex": "(..)"}` | First group of the expression on line N |
| `{"lines": [a, b]}` | Lines a to b, unchanged |
| `{"whole": true}` | The whole file |
| `{"env": "KEY"}` | A dotenv value |
| `{"json": "a.b"}` | The value at a JSON path |
| `{"literal": "x"}` | A literal |

N and k start at 1. Every object also accepts:

- `"file"`: a file relative to `base`
- `"encoding"`: the text encoding of the file, such as `cp1252`. Default: that of the whole spec, set next to `"base"`, otherwise `utf-8`
- `"strip": true`: remove surrounding whitespace
- `"contains"`: a non-secret anchor the line must contain; the import stops if lines have moved

## Other entry fields

- `"tags"`: a list, or one string for a single tag
- `"protected": [names]` stores attributes protected. Existing ones keep their protection unless listed in `"unprotected"`
- `{"ref": "Shared/..."}`: store the username or password as a reference
- Attachments: `{"file": ..}` or `{"name": .., "content": <locator>}`
- `"ssh_agent": {"attachment", "lifetime", "add_at_open", "confirm"}`

## Guarantees

- Nothing is written until every value is found. A file that does not fit its encoding stops the import
- The database is backed up first, unless nothing changes
- It can be repeated; each entry reports created, updated or unchanged. An unchanged one gets no new version in its history
