# Queries by AI agents

Every call unlocks the database again, unless [`KPX_MCP_CACHE_SECONDS`](commands.md#settings) is set, so fewer steps are faster.

| Known | First step | Then |
|---|---|---|
| IP, host name, website, SSH alias | `kp_host` | Use the `ref` of the login. When nothing is found, follow the `hint` |
| Some keywords | `kp_search`, words separated by spaces | Use the `ref` of the entry |
| Only the area, or a place for a new entry | `kp_groups` | Pass the path as `group` to `kp_search` |
| Exact path | Use `kp://{Group/Title}` directly | If several entries share it, use one of the listed `uuid:` |

## Using a value

| Purpose | Way |
|---|---|
| Run a command, reach many hosts | `kpx run`: the value never enters the chat |
| Produce a config file | `kp_render_env` |
| Load an SSH key | `kp_ssh_add` |
| The value itself must be seen | `kp_get_secret`, as a last resort |

The `kp_` tools in this table need `KPX_MCP_REVEAL=1`. `kp_render_env` also needs `KPX_MCP_FILES=1` and an absolute path in a directory of `KPX_MCP_FILE_DIRS`, and `format` for a file that a shell or a dotenv library reads.

## Rules
- Results are ordered: whole phrase, then words at the start of a word, then words anywhere. When `total` is larger than `count`, narrow the query.
- `ambiguous: true` means the same address exists at several sites. Pass `site`, do not guess.
- A `ref` names one entry and works in every tool; pass it on unchanged. Append `#FIELD`, or `#{Field name}` with spaces, for another field.
- When a result has `warnings`, a secret was stored where every search can show it: protect the attribute.
