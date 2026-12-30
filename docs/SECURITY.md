# Security

## Report a vulnerability

Use **Security → Report a vulnerability** on the GitHub repository. Do not open a public issue, and never include real passwords or a database file.

## What the MCP server exposes

| Setting | The agent can |
|---|---|
| Default | Search and list entries: titles, usernames, URLs, notes, tags, unprotected attributes, attachment names |
| `KPX_MCP_REVEAL=1` | Also read passwords, protected attributes, TOTP codes and attachments, write them to files, load SSH keys, and compare files with stored values |
| `KPX_MCP_WRITE=1` | Also add, change and delete entries |
| `KPX_MCP_GROUPS=A,B` | Do all of this only inside these groups |

Tools that are not allowed are not offered to the agent at all.

## What this does not protect against

- **An agent with a shell.** It can run `kpx secret` itself, with your permissions. The MCP settings only help when the agent has no shell, or when `kpx` is blocked there.
- **Secrets in notes or unprotected attributes.** They are treated as metadata and are visible. Store them as the password or as a protected attribute; `kpx` warns about names that look like secrets.
- **References out of the allowed groups.** A `{REF:…}` you created in an allowed entry is followed, even if its target is in another group.
- **Values once revealed.** They become part of the conversation and are sent to the AI provider.
- **Programs running as you.** They can read the environment of `kpx run` commands, and possibly the keychain. The commands themselves do not receive `KPX_PASSWORD`.
- **Whoever holds the key file.** A database locked only by a key file is open to anyone who has both files. Do not store them together in a synced folder.

## Writing safely

One write at a time holds a lock from opening to saving, shared by all `kpx` commands and MCP servers on the computer. The new version goes to a temporary file, is opened again to check it, and then replaces the database in one step. A crash leaves either the old or the new version.

What this does not cover:

- **KeePassXC does not use this lock.** A write is refused if the file changed since it was opened. Between the last check and the replacement there is a very short gap in which a save by another program would be overwritten. The version kept before the write does not contain that save.
- **Unsaved changes in an open KeePassXC window.** Save them before you let an agent write.
- **Other computers.** Two computers writing to the same synced or network folder may not see each other's lock, and versions up to 1.1.0 ignore it.
- **Hard links.** The replacement updates only the path you use. Symbolic links are followed.

## Files

| File | Protection |
|---|---|
| Database | Encrypted, mode 600 when created by `kpx init`; later writes keep its permissions |
| Backups, previous versions | Encrypted, mode 600 |
| Key file created by `kpx init` | Mode 400 |
| Master password | System keychain, only after `kpx login` or `kpx init --password` |
| Rendered files, exported attachments | Plaintext, mode 600; delete them after use |
| Operation log | Entry paths and field names, including each one shown, never values |

Windows has no such modes: files inherit the permissions of their folder.
