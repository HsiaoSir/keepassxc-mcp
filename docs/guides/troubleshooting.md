# Troubleshooting

1. Run `kpx doctor`. It checks settings, file permissions, the database, backups and the log, shows no secrets and creates no database. When `ok` is `false`, read the `detail` of the failed check.
2. Every error carries a `request_id`. Look it up in the log:

   ```sh
   grep <request_id> ~/.local/state/kpx/operations.log*
   ```

3. For more detail, repeat with `KPX_LOG_LEVEL=DEBUG`. It adds the loaded settings and the time taken to unlock the database and run `ssh-add`.

| Message | Fix |
|---|---|
| `no database at …` | Correct `KPX_DB`, or create one with `kpx init` |
| `no master password or key file …` | `kpx login`, or set `KPX_KEYFILE` |
| `wrong master password or key file …` | `kpx login` again; check `KPX_KEYFILE`. If the database uses no key file, set it empty |
| `system keychain is not available …` | Common on servers without a desktop: set `KPX_PASSWORD` |
| `vault is KDBX 3 …` | In KeePassXC, save the database as KDBX 4 |
| An MCP tool is missing | It is not allowed, see [Settings](commands.md#settings) |

An MCP client passes only the variables in its own configuration, so a value exported in your shell may not reach the server.
