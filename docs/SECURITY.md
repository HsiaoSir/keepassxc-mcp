# Security

## Report a vulnerability

Use **Security → Report a vulnerability** on the GitHub repository. Do not open a public issue, and never include real passwords or a database file.

## What the MCP server exposes

| Setting | The agent can |
|---|---|
| Default | Search and list entries: titles, usernames, URLs, notes, tags, unprotected attributes, attachment names |
| `KPX_MCP_REVEAL=1` | Also read passwords, protected attributes and TOTP codes, and load SSH keys |
| `KPX_MCP_WRITE=1` | Also add, change and delete entries |
| `KPX_MCP_FILES=1` with `KPX_MCP_FILE_DIRS=…` | With reveal: also write rendered files and attachments, and compare files with stored values. With write: also import files. Only in these directories |
| `KPX_MCP_GROUPS=A,B` | Do all of this only inside these groups |

Tools that are not allowed are not offered to the agent at all.

**Files.** The real path is checked, so `..` and links do not lead out of the directories. The database, its key file, backups, lock and log and the settings file are refused even inside them. Keep the directories small: an agent that may write to your home directory can change your shell settings, and one with write permission can store any file it can read there in the database and then show it.

**Groups.** A `{REF:…}` to an entry outside the allowed groups is not followed, its target is not named, and none can be written.

## What this does not protect against

- **An agent with a shell.** It can run `kpx secret` itself, with your permissions. The MCP settings only help when the agent has no shell, or when `kpx` is blocked there.
- **Secrets in notes or unprotected attributes.** They are treated as metadata and are visible. Store them as the password or as a protected attribute; `kpx` warns about names that look like secrets.
- **Other programs changing a directory at the same moment.** A path is checked before it is used; a program running as you could swap a link in between.
- **Files loaded by a shell.** Choose the format `shell` or `dotenv`, or a password can run as a command. Only names like `.env` are checked without a format.
- **Values once revealed.** They become part of the conversation and are sent to the AI provider.
- **Programs running as you.** They can read the environment of `kpx run` commands, and possibly the keychain. The commands themselves do not receive `KPX_PASSWORD`.
- **Whoever holds the key file.** A database locked only by a key file is open to anyone who has both files. Do not store them together in a synced folder.

## Keeping the database unlocked

By default every MCP call unlocks the database and drops it afterwards. With `KPX_MCP_CACHE_SECONDS=60`, the server keeps it in memory for 60 seconds after unlocking, 900 at most. The CLI never does.

What it costs: during that time the memory of the server holds the whole decrypted database, the master password if there is one, and the content of the key file. This includes groups the agent may not see. A program that can read this memory, a crash dump or swapped memory can reveal them. Without the setting the same is true while a call runs, and after a failed call until Python next cleans up.

What stays the same:

- **Every call reads the database file and compares all of it** with the one that was unlocked, so changes by KeePassXC or another program are seen at once.
- **Every call needs the credentials again.** After the key file is removed or changed, or `kpx logout` removes the password in use, the next call drops the database and fails like without the setting. The removal itself does not reach a running server: without another call, the database stays in memory until the time is over.
- **Permissions, groups and the log** apply to every call.
- **Writes** open the database again, and drop the kept one when they end.

The time starts when the database is unlocked, and use does not extend it. Then the server drops the database by itself, or when a call that is still running ends. The timer may stand still while the computer sleeps; the first call afterwards does not use a database whose time is over, but until then it can stay in memory. Python cannot overwrite the memory it releases, so parts may remain readable until something else uses it. To be sure, stop the MCP server.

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
| Settings file | Paths only, mode 600. Whoever can change it can make `kpx` open another database |
| Key file created by `kpx init` | Mode 400 |
| Master password | System keychain, only after `kpx login` or `kpx init --password` |
| Rendered files, exported attachments | Plaintext, mode 600; delete them after use |
| Operation log | Entry paths and field names, including each one shown, never values |

Windows has no such modes: files inherit the permissions of their folder.
