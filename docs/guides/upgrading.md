# Upgrading from 1.1

What to change after an update. Everything not listed works as before.

## The database must be chosen

There is no default path any more, neither for the database nor for the key file.

| Before | Now | What to do |
|---|---|---|
| Without `KPX_DB`, `~/Vaults/ai.kdbx` is used | It is an error that says how to choose one | `kpx config ~/Vaults/ai.kdbx`, with `--keyfile ~/.config/kpx/ai.key` if you use that key file |
| Without `KPX_KEYFILE`, `~/.config/kpx/ai.key` is used if it exists | No key file is used | The same command, also if you set `KPX_DB` |
| `kpx init` creates a key file at the default path | It needs a path and a way to unlock | `kpx init PATH --password`, or `--keyfile PATH` |

If a file is at the former default path, the error shows the complete command. Nothing changes for you if `KPX_DB`, and `KPX_KEYFILE` if needed, are already set. The master password in the keychain stays valid.

To avoid any interruption, write the file before you update; 1.1 ignores it:

```sh
mkdir -p ~/.config/kpx
cat > ~/.config/kpx/config.json <<'END'
{"database": "~/Vaults/ai.kdbx", "keyfile": "~/.config/kpx/ai.key"}
END
```

Leave out `keyfile` if you do not use one. Check the result with `kpx doctor` after the update, and restart the MCP clients.

`kpx locate` treats `kp://{Group/Title}` as an example in a document and no longer does so for its Chinese form.

## References and secrets

| Before | Now | What to do |
|---|---|---|
| `ref` in results is `kp://{Group/Title}` | `ref` is `kp://{uuid:<hex>}`, which stays valid when the entry is renamed or moved | Nothing, if you pass the `ref` on unchanged. Read `path` for the readable name |
| A path shared by several entries or groups means the first one | It is an error that lists `uuid:<hex>` of each | Use one of the listed identifiers, or rename the entries |
| `kpx set X --attr KEY=value` and imports remove the protection of `KEY` unless `--protect KEY` is repeated | The attribute keeps its protection | Remove it on purpose with `--unprotect KEY`, or `unprotected` over MCP and in an import spec. Check attributes you changed with 1.1: `kpx get X` shows the value of an unprotected one |
| `protected` ignores names that do not exist | It is an error | Correct the name |
| `kpx run --env NAME=Group/Title` | `--env` and `--askpass` take only `kp://…` or `uuid:…` | Write `NAME='kp://{Group/Title}'` |
| Commands started by `kpx run` inherit `KPX_PASSWORD` | They do not | If such a command calls `kpx` itself, use `kpx login`, or pass the values it needs with `--env` |
| `kp://{A/B}#` followed by a space or sign is read as the password | It is an error, and nothing is written | Remove the `#`, or write the field name. Names with spaces go in braces: `#{API Key}` |
| Text after the closing brace, as in `kpx secret 'kp://{A/B}x'`, is ignored | It is an error | Correct the reference |
| An empty value for `--password -` | It is an error | Use `--password ''` |

New: `--otp -` and `--secret-attr NAME` take secrets without putting them on the command line.

## Files over MCP

`kp_render_env`, `kp_attachment_export`, `kp_locate`, `kp_attachment_import` and `kp_import_spec` read or write files on your computer. They are now off, even with `KPX_MCP_REVEAL=1` or `KPX_MCP_WRITE=1`.

| Before | Now | What to do |
|---|---|---|
| File tools come with the reveal or write permission | They also need `KPX_MCP_FILES=1` and `KPX_MCP_FILE_DIRS` | Add both to the MCP configuration, for example `"KPX_MCP_FILES": "1", "KPX_MCP_FILE_DIRS": "/path/to/project"`. Name the smallest directory that is enough |
| Any path, also relative or with `..` | Absolute paths inside those directories. Links that lead outside, the database, its backups and its log are refused | Let the agent use absolute paths |
| `kp_render_env` overwrites | It fails if the file exists | Pass `overwrite=true`. `kpx render` still overwrites |

The command line has no such limits.

## Rendered .env files and exported attachments

| Before | Now | What to do |
|---|---|---|
| Rendering `.env`, `*.env` or `.env.*` inserts every value as it is | Without a format, a value with special characters is an error | Choose `--format shell` or `dotenv`, see [Rendering files](commands.md#rendering-files). `--format raw` restores the old behavior |
| Exporting into a directory uses any attachment name | Names with a path, a drive, reserved characters or reserved Windows names are refused | Give the full path of the new file |

## Limited groups

These apply only with `KPX_MCP_GROUPS`:

| Before | Now | What to do |
|---|---|---|
| A `{REF:…}` to an entry in another group is followed | It is not, and its target is not named | Add the group of the shared entry to `KPX_MCP_GROUPS`, or copy the value into an allowed entry |
| Any `{REF:…}` can be written | Only one that names an allowed entry by identifier, `{REF:P@I:…}` | Use that form |

## Results and exit codes

| Before | Now | What to do |
|---|---|---|
| `kpx doctor` exits with 0 even if a check fails | It exits with 1; the output is the same, with `settings` added | In a script that only reads the output, allow the exit code |
| `kpx lint` and `kp_lint` list `missing_notes`, `missing_tags` and `site_login_without_url` | Only `counts` has them, with a `hint` | `kpx lint --hygiene`, or `hygiene=true` over MCP |
| `kpx host` leaves out `Shared`, `People`, `SSH Keys`, `PKI`, `External` and `Archive` | It searches every group | To keep it: `kpx config --host-skip-group Shared --host-skip-group People` and so on |
| A file that is not UTF-8 is imported with damaged characters | The import stops and nothing is written | Name the `encoding` in the spec. Look for `�` in values imported with 1.1: `kpx search '�'` finds it in visible fields only |
| `"tags": "ai-ok"` in an import spec becomes five tags | One tag | Correct entries imported that way with `kpx set REF --tag ai-ok` |
| A tag with a comma or semicolon is split | It is an error | Give the tags as a list |
| `backup` is always a path after an import or a change of several entries | It is `null` if nothing changed | Allow `null` |
| An empty attribute is `null` | It is `""` | Allow both |

New: `kpx groups` and `kp_groups` list the groups. Entries whose content does not change get no new version in their history, and the database is not written.
