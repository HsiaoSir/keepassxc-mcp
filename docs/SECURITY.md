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
- **Secrets in notes or unprotected attributes.** They are treated as metadata and are visible. Store them as the password or as a protected attribute.
- **References out of the allowed groups.** A `{REF:…}` you created in an allowed entry is followed, even if its target is in another group.
- **Values once revealed.** They become part of the conversation and are sent to the AI provider.
- **Programs running as you.** They can read the environment of `kpx run` commands, and possibly the keychain.
- **Whoever holds the key file.** A database locked only by a key file is open to anyone who has both files. Do not store them together in a synced folder.

## Files

| File | Protection |
|---|---|
| Database, backups | Encrypted, mode 600 |
| Key file created by `kpx init` | Mode 400 |
| Master password | System keychain, only after `kpx login` or `kpx init --password` |
| Rendered files, exported attachments | Plaintext, mode 600; delete them after use |
| Operation log | Entry paths and field names, never values |

Windows has no such modes: files inherit the permissions of their folder.
