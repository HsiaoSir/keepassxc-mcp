# Troubleshooting

1. Run `kpx doctor`. It checks settings, file permissions, the database, backups and the log, shows no secrets and creates no database. When `ok` is `false`, the exit code is 1; read the `detail` of the failed check.
2. Every error carries a `request_id`. Look it up in the log:

   ```sh
   grep <request_id> ~/.local/state/kpx/operations.log*
   ```

3. For more detail, repeat with `KPX_LOG_LEVEL=DEBUG`. It adds the loaded settings and the time taken to unlock the database and run `ssh-add`.

| Message | Fix |
|---|---|
| `no database is configured …` | `kpx config /path/to/Passwords.kdbx`; see [Settings](commands.md#settings) |
| `the settings file … ` | Correct the named setting, or delete the file and run `kpx config` again |
| `no database at …` | Correct the path with `kpx config` or in `KPX_DB`, or create one with `kpx init` |
| `no master password or key file …` | `kpx login`, or name the key file with `kpx config --keyfile PATH` |
| `wrong master password or key file …` | `kpx login` again; check the key file with `kpx config`. If the database uses none, run `kpx config --keyfile ''` |
| `system keychain is not available …` | Common on servers without a desktop: set `KPX_PASSWORD` |
| `database … is busy …` | Another `kpx` operation is writing and nothing was saved. Retry, or raise `KPX_LOCK_TIMEOUT` if unlocking is slow |
| `vault changed on disk …` | Another program saved the database in the meantime and nothing was saved. Retry |
| `… failed verification …` | The new version could not be read back and nothing was saved. Report it |
| `vault is KDBX 3 …` | In KeePassXC, save the database as KDBX 4 |
| `… entries match …` | Several entries have this path. Use one of the listed `uuid:` identifiers |
| `cannot read the reference …` | The name after `#` or a brace is missing. Write names with spaces as `#{Field name}` |
| `… is not allowed …` | The path is outside `KPX_MCP_FILE_DIRS`, is relative, contains `..` or belongs to the database |
| `… outside the allowed groups` | A `{REF:…}` leads out of `KPX_MCP_GROUPS`. Add the group of its target |
| `the value has characters …` | Choose a format, see [Rendering files](commands.md#rendering-files) |
| `… is not valid utf-8 …` | Save the source file as UTF-8, or name its `encoding`, see [Locators](bulk-import.md#locators) |
| An MCP tool is missing | It is not allowed, see [Settings](commands.md#settings) |

An MCP client passes only the variables in its own configuration, so a value exported in your shell may not reach the server. What `kpx config` saved always does. If the settings are missing or wrong, the server still starts, and every tool answers with the reason. A corrected database works at once; restart the client after a change of permissions.

## Restore an earlier version

1. Close the database in KeePassXC and stop the MCP clients.
2. Pick a file from `backups/previous/` next to the database, or from `backups/` for the copies made before deletes, imports and edits of several entries. The time in the names under `previous/` is UTC.
3. Copy the current database somewhere else, then copy the chosen file over it. It opens with the same master password and key file, unless you changed them since.
