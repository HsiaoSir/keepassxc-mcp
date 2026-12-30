# Commands and settings

The `kpx` CLI and the `kpx-mcp` server share one core and return JSON.

| CLI | MCP | Purpose |
|---|---|---|
| `kpx search` | kp_search | Find entries by title, username, URL, notes, path, tag, attribute name or unprotected attribute value |
| `kpx host` | kp_host | Find a host or website by address, name, SSH alias or group, also if the stored URL has no `https://`; marks addresses used at several sites |
| `kpx groups [PARENT]` | kp_groups | List groups and how many entries each holds |
| `kpx get` | kp_get_entry | One entry; secrets are masked unless revealed with `--reveal` |
| `kpx lint [--hygiene]` | kp_lint | Broken references, repeated secrets, expiry. Missing notes, tags and URLs are counted; `--hygiene` lists them |
| `kpx add/set/rm` | kp_add, kp_set, kp_delete (write) | Change entries |
| `kpx attach` | kp_attachment_import (write, files) | Attach a file |
| `kpx import` | kp_import_spec (write, files) | Create or update many entries, see [Bulk import](bulk-import.md) |
| `kpx secret` | kp_get_secret (reveal) | One value, with `{REF}` resolved |
| `kpx totp` | kp_totp (reveal) | Current TOTP code |
| `kpx export` | kp_attachment_export (reveal, files) | Save an attachment, mode 600 |
| `kpx render [--format …]` | kp_render_env (reveal, files) | Fill a `kp://` template into a file, mode 600, see [Rendering files](#rendering-files) |
| `kpx ssh-add` | kp_ssh_add (reveal) | Hand a private key to `ssh-add` through stdin. Not on Windows |
| `kpx locate PATH… [-r] [--problems]` | kp_locate (reveal, files) | Whether values in files are already stored, and where. Returns paths and line numbers only |
| `kpx run [--env NAME=kp://…] [--askpass kp://…] -- CMD…` | none | Run a command with values in its environment, unlocking once. `--askpass` answers ssh and sudo prompts; not on Windows |
| `kpx config [DATABASE] [--keyfile PATH] [--backup-dir PATH] [--host-skip-group GROUP]` | none | Choose an existing database, or show the current choice. Never changes the database |
| `kpx init DATABASE [--password] [--keyfile PATH]` | none | Create a database, unlocked by a master password, a key file or both |
| `kpx login`, `kpx logout` | none | Store or remove the master password in the system keychain |
| `kpx doctor` | none | Check settings, permissions, database and tools. Exits with 1 if a check fails |
| `kpx gen` | none | Generate a password without storing it |

Tools marked *write*, *reveal* or *files* are offered only when `KPX_MCP_WRITE`, `KPX_MCP_REVEAL` or `KPX_MCP_FILES` is `1`; tools with two marks need both. The CLI is not restricted.

## References

Results contain a `ref` such as `kp://{uuid:<hex>}`. It names exactly one entry, whatever its title, and works in every command, tool and template. These also work:

- `Group/Sub/Title`
- `kp://Group/Sub/Title`
- `kp://{Path With Spaces/Title}#field`
- `uuid:<hex>`, `uuid:<hex>#field`

If several entries or groups share a path, the command fails and lists `uuid:<hex>` of each; nothing is guessed. `uuid:<hex>` also names a group, for example in `kpx rm --group` or in `kpx add 'uuid:<hex>/Title'`. Templates replace only references that start with `kp://`. `--env` and `--askpass` take `kp://…` or `uuid:…`, not a bare path.

Write field names with spaces or signs in braces: `kp://{Group/Title}#{API Key}`. Letters of any language need none. A `#` without a readable name is an error, and nothing is written.

`field` is `password` (default), `username`, `url`, `notes`, `otp`, `totp` or an attribute name. Up to five levels of `{REF}` are followed.

## Entering secrets

Other programs on the computer can see the command line, and the shell keeps it in its history. Leave secrets out of it:

```sh
kpx add Web/Shop --password - --otp - --secret-attr API_KEY    # asks for each
printf '%s\n' "$PW" "$KEY" | kpx set Web/Shop --password - --secret-attr API_KEY
```

Without a terminal the values are read from stdin, one per line, always in the order password, OTP, attributes. A single value may have several lines.

`--secret-attr` protects the attribute. Changing an attribute keeps its protection; `--protect NAME` and `--unprotect NAME` change it. When an unprotected attribute has a name like `token` or `API_KEY`, the result has `warnings`.

## Rendering files

Prefer `kpx run`: the value never reaches the disk, and nothing has to be quoted. If a program needs a file, choose the format by the program that reads it:

| Format | For | Values |
|---|---|---|
| `shell` | Files that sh, dash, bash or zsh load with `source` or `.`. Not fish or csh | All. The value is in single quotes, so nothing in it runs |
| `dotenv` | python-dotenv, Node.js dotenv (also with dotenv-expand). A shell can load it too | An error for `'`, `\`, `$`, tabs and line breaks, which these readers treat differently |
| `raw` | Everything else, such as YAML, JSON or INI | Inserted as they are, without any quoting; check that the file stays valid |

`shell` and `dotenv` need every reference in a line of the form `NAME=reference`. Next to the reference only letters, digits and `_@%+=:,./-` may stand, as in `URL=https://user:kp://{Web/API}@host`.

Without `--format` the values are inserted as they are, but a file named `.env`, `*.env` or `.env.*` takes only values made of those harmless characters. Files with other names are not checked, so name the format if a shell will load them.

`docker run --env-file` keeps quotes as part of the value: use `kpx run --env NAME='kp://…' -- docker run -e NAME …` instead.

## Settings

`kpx config` keeps the database in `~/.config/kpx/config.json`, on every platform. The CLI, background scripts and MCP servers started by desktop programs all read it, so nothing has to be repeated:

```json
{
  "database": "/home/me/Passwords.kdbx",
  "keyfile": "/home/me/keys/passwords.key",
  "backup_dir": "/home/me/backups",
  "host_skip_groups": ["Archive"]
}
```

- Only `database` is needed. Paths are absolute or start with `~`
- A variable in the environment takes precedence. If `KPX_DB` names another database, the file is not used at all, because its key file and backups belong to the first one
- The file holds no passwords and no permissions. An unknown setting is an error
- `kpx doctor` shows each value and where it comes from

| Variable | In the file | Default |
|---|---|---|
| `KPX_DB` | `database` | None; must be set |
| `KPX_KEYFILE` | `keyfile` | None; set it empty to ignore the one in the file |
| `KPX_BACKUP_DIR` | `backup_dir` | `<database folder>/backups` |
| `KPX_HOST_SKIP_GROUPS` | `host_skip_groups` | None; groups that `kpx host` and the URL check of `kpx lint` leave out, subgroups included. Separated by commas in the variable |

These can only be set in the environment, the `KPX_MCP_…` ones in that of the MCP server:

| Variable | Default |
|---|---|
| `KPX_PASSWORD` | Not set; prefer `kpx login` |
| `KPX_MCP_WRITE` | `0` |
| `KPX_MCP_REVEAL` | `0` |
| `KPX_MCP_FILES` | `0`; `1` needs `KPX_MCP_FILE_DIRS` |
| `KPX_MCP_FILE_DIRS` | None; absolute directories the file tools may use, separated by `:` (`;` on Windows), subdirectories included |
| `KPX_MCP_GROUPS` | All groups; otherwise paths separated by commas, subgroups included |
| `KPX_MCP_CACHE_SECONDS` | `0`; seconds, up to `900`, that the MCP server keeps the database unlocked between reads, see [what it costs](../SECURITY.md#keeping-the-database-unlocked). `60` suits most conversations |
| `KPX_LOCK_TIMEOUT` | `60`; seconds to wait while another `kpx` operation writes |
| `KPX_STATE_DIR` | `~/.local/state/kpx` |
| `KPX_LOG` | `<KPX_STATE_DIR>/operations.log`; the date is appended |
| `KPX_LOG_LEVEL` | `INFO`; also `DEBUG`, `WARN`, `ERROR` |
| `KPX_LOG_RETENTION_DAYS` | `365` |

## Files next to the database

- `.<name>.kpx-lock`: an empty file that makes writes take turns. It stays; do not delete it while `kpx` is running
- `previous/` in the backup folder: the versions before the last 10 writes. Older ones are removed. Other backups are never removed

## Operation log

JSON lines in one file per day, `operations.log.YYYY-MM-DD`. Files past the retention are deleted. It holds names and paths, never values; `read_secret` names each entry and field that was shown. See [Troubleshooting](troubleshooting.md).
