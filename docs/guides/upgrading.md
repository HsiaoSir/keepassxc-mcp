# Upgrading from 1.1 to 2.0

**Already on 2.0?** Version 2.1 needs no preparation: run the command below and restart the MCP clients. The settings file, the database and the environment of the MCP clients stay as they are. If you installed from a clone, step 2 shows how, with `v2.1.0`.

```sh
uv tool install git+https://github.com/HsiaoSir/keepassxc-mcp@v2.1.0
```

**Still on 1.1?** Follow the steps, then do the same.

Update soon: with 1.1.0 and earlier, two writes at the same time can damage the database. The database itself needs no conversion, and 1.1 can still open it afterwards.

## 1. Prepare

1. Stop the MCP clients and save open changes in KeePassXC.
2. Run `kpx doctor` and note the paths at `database` and `keyfile`. A `keyfile` that is `not used` means that a password alone opens the database.
3. Copy the database, and the key file if there is one, to a safe place.
4. Write both paths to the settings file, because 2.0 has no default paths. Version 1.1 ignores this file, so you can do it before the update:

   ```sh
   cat > ~/.config/kpx/config.json <<'END'
   {"database": "~/Vaults/ai.kdbx", "keyfile": "~/.config/kpx/ai.key"}
   END
   ```

   Without a key file, write only the database: `{"database": "~/Vaults/ai.kdbx"}`. If the folder `~/.config/kpx` does not exist, create it first. On Windows, skip this step and run `kpx config` with the path after the update.

You can skip the file if `KPX_DB`, and `KPX_KEYFILE` if you need it, are set both in your shell and in the configuration of every MCP client.

## 2. Update

```sh
uv tool install git+https://github.com/HsiaoSir/keepassxc-mcp@v2.0.0
```

If you installed from a clone with `-e`, run `git fetch --tags`, `git checkout v2.0.0` and `uv tool install --force -e .` in it instead.

## 3. Check

1. Run `kpx doctor`. `ok` must be `true`, `versions` must show `kpx-mcp` 2.0.0, and `settings` shows which database is used and why. The master password in the keychain stays valid; run `kpx login` only if the `vault` check asks for it.
2. Run `kpx search` with the name of an entry you know.
3. If your agent renders, imports, exports or compares files, add `KPX_MCP_FILES` and `KPX_MCP_FILE_DIRS`, see [Files over MCP](#files-over-mcp).
4. Start the MCP clients again.
5. Read [What changed](#what-changed) if scripts or templates use `kpx`.

## Go back to 1.1

```sh
uv tool install git+https://github.com/HsiaoSir/keepassxc-mcp@v1.1.0
```

Version 1.1 ignores the settings file: without `KPX_DB` and `KPX_KEYFILE` it uses the former default paths again. It has no protection against writes at the same time, so let only one program write. Entries written with 2.0 stay readable; templates and scripts with a `kp://{uuid:…}` reference work too. To restore the database as well, use your copy or [an earlier version](troubleshooting.md#restore-an-earlier-version).

## What changed

Everything not listed works as before.

### The database must be chosen

| Before | Now | What to do |
|---|---|---|
| Without `KPX_DB`, `~/Vaults/ai.kdbx` is used | It is an error that says how to choose one | `kpx config ~/Vaults/ai.kdbx`, with `--keyfile ~/.config/kpx/ai.key` if you use that key file |
| Without `KPX_KEYFILE`, `~/.config/kpx/ai.key` is used if it exists | No key file is used | The same command, also if you set `KPX_DB` |
| `kpx init` creates a key file at the default path | It needs a path and a way to unlock | `kpx init PATH --password`, or `--keyfile PATH` |

If a file is at the former default path, the error shows the complete command.

`kpx locate` treats `kp://{Group/Title}` as an example in a document and no longer does so for its Chinese form.

### References and secrets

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

### Files over MCP

`kp_render_env`, `kp_attachment_export`, `kp_locate`, `kp_attachment_import` and `kp_import_spec` read or write files on your computer. They are now off, even with `KPX_MCP_REVEAL=1` or `KPX_MCP_WRITE=1`.

| Before | Now | What to do |
|---|---|---|
| File tools come with the reveal or write permission | They also need `KPX_MCP_FILES=1` and `KPX_MCP_FILE_DIRS` | Add both to the MCP configuration, for example `"KPX_MCP_FILES": "1", "KPX_MCP_FILE_DIRS": "/path/to/project"`. Name the smallest directory that is enough |
| Any path, also relative or with `..` | Absolute paths inside those directories. Links that lead outside, the database, its backups and its log are refused | Let the agent use absolute paths |
| `kp_render_env` overwrites | It fails if the file exists | Pass `overwrite=true`. `kpx render` still overwrites |

The command line has no such limits.

### Rendered .env files and exported attachments

| Before | Now | What to do |
|---|---|---|
| Rendering `.env`, `*.env` or `.env.*` inserts every value as it is | Without a format, a value with special characters is an error | Choose `--format shell` or `dotenv`, see [Rendering files](commands.md#rendering-files). `--format raw` restores the old behavior |
| Exporting into a directory uses any attachment name | Names with a path, a drive, reserved characters or reserved Windows names are refused | Give the full path of the new file |

### Limited groups

These apply only with `KPX_MCP_GROUPS`:

| Before | Now | What to do |
|---|---|---|
| A `{REF:…}` to an entry in another group is followed | It is not, and its target is not named | Add the group of the shared entry to `KPX_MCP_GROUPS`, or copy the value into an allowed entry |
| Any `{REF:…}` can be written | Only one that names an allowed entry by identifier, `{REF:P@I:…}` | Use that form |

### Results and exit codes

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
