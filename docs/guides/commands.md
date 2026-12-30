# Commands and settings

The `kpx` CLI and the `kpx-mcp` server share one core and return JSON.

| CLI | MCP | Purpose |
|---|---|---|
| `kpx search` | kp_search | Find entries by title, username, URL, notes, path, tag, attribute name or unprotected attribute value |
| `kpx host` | kp_host | Find a host by IP, name, SSH alias or group; marks addresses used at several sites |
| `kpx get` | kp_get_entry | One entry without its secrets |
| `kpx lint` | kp_lint | Broken references, repeated secrets, missing notes, tags or URLs, expiry |
| `kpx add/set/rm` | kp_add, kp_set, kp_delete (write) | Change entries |
| `kpx attach` | kp_attachment_import (write) | Attach a file |
| `kpx import` | kp_import_spec (write) | Create or update many entries, see [Bulk import](bulk-import.md) |
| `kpx secret` | kp_get_secret (reveal) | One value, with `{REF}` resolved |
| `kpx totp` | kp_totp (reveal) | Current TOTP code |
| `kpx export` | kp_attachment_export (reveal) | Save an attachment, mode 600 |
| `kpx render` | kp_render_env (reveal) | Fill a `kp://` template into a file, mode 600 |
| `kpx ssh-add` | kp_ssh_add (reveal) | Hand a private key to `ssh-add` through stdin. Not on Windows |
| `kpx locate PATH… [-r] [--problems]` | kp_locate (reveal) | Whether values in files are already stored, and where. Returns paths and line numbers only |
| `kpx run [--env NAME=kp://…] [--askpass kp://…] -- CMD…` | none | Run a command with values in its environment, unlocking once. `--askpass` answers ssh and sudo prompts; not on Windows |
| `kpx init [--password]` | none | Create a database, unlocked by a new key file or a master password |
| `kpx login`, `kpx logout` | none | Store or remove the master password in the system keychain |
| `kpx doctor` | none | Check settings, permissions, database and tools |
| `kpx gen` | none | Generate a password without storing it |

Tools marked *write* or *reveal* are offered only when `KPX_MCP_WRITE` or `KPX_MCP_REVEAL` is `1`. The CLI is not restricted.

## References

- `Group/Sub/Title`
- `kp://Group/Sub/Title`
- `kp://{Path With Spaces/Title}#field`
- `uuid:<hex>`

`field` is `password` (default), `username`, `url`, `notes`, `otp`, `totp` or an attribute name. Up to five levels of `{REF}` are followed.

## Settings

| Variable | Default |
|---|---|
| `KPX_DB` | `~/Vaults/ai.kdbx` |
| `KPX_KEYFILE` | `~/.config/kpx/ai.key` if it exists; set it empty to use no key file |
| `KPX_PASSWORD` | Not set; prefer `kpx login` |
| `KPX_MCP_WRITE` | `0` |
| `KPX_MCP_REVEAL` | `0` |
| `KPX_MCP_GROUPS` | All groups; otherwise paths separated by commas, subgroups included |
| `KPX_BACKUP_DIR` | `<database folder>/backups` |
| `KPX_LOCK_TIMEOUT` | `60`; seconds to wait while another `kpx` operation writes |
| `KPX_STATE_DIR` | `~/.local/state/kpx` |
| `KPX_LOG` | `<KPX_STATE_DIR>/operations.log`; the date is appended |
| `KPX_LOG_LEVEL` | `INFO`; also `DEBUG`, `WARN`, `ERROR` |
| `KPX_LOG_RETENTION_DAYS` | `365` |

## Files next to the database

- `.<name>.kpx-lock`: an empty file that makes writes take turns. It stays; do not delete it while `kpx` is running
- `<KPX_BACKUP_DIR>/previous/`: the versions before the last 10 writes. Older ones are removed. Other backups are never removed

## Operation log

JSON lines in one file per day, `operations.log.YYYY-MM-DD`. Files past the retention are deleted. It holds names and paths, never values. See [Troubleshooting](troubleshooting.md).
