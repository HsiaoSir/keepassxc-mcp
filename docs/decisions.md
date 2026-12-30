# Decisions

## Security
- **The MCP server is read-only and hides values by default**: connecting an agent must not hand over the whole database.
- **Tools that are not allowed are not registered**: a refused tool still invites the agent to try.
- **`kp_locate` needs the reveal permission**: comparing a file of guesses with stored values can confirm a weak password.
- **`kp_render_env`, `kp_attachment_export` and `kp_ssh_add` need the reveal permission**: they hand out the value by another route.
- **`--env` and `--askpass` refuse anything but a reference, without repeating it**: a password typed there by mistake must not reach the screen or the log.
- **A changed attribute keeps its protection**: rotating a key must not make it searchable.
- **Child processes do not receive `KPX_PASSWORD`**: a command needs the values it was given, not the whole database.
- **An entry outside the allowed groups is reported as not found**: a different message would confirm that it exists.
- **`KPX_MCP_GROUPS` set without a group is an error**: it must never fall back to all groups. `KPX_MCP_FILES` without a directory is one for the same reason.
- **File tools need a permission and a directory**: either permission alone would let an agent without a shell read or replace any file of the user.
- **The database and its files are refused in every directory**: a rendered file must not replace the database or its lock.
- **References out of the allowed groups are neither followed nor written**: otherwise an agent could link to an entry it cannot see and read it through the link. Other forms than `{REF:x@I:…}` are refused, because KeePassXC would resolve them.
- **An `.env` file without a format takes only harmless values**: the reader is unknown, and a shell would run parts of the password.
- **The `dotenv` format refuses characters instead of escaping them**: python-dotenv replaces `${…}` inside single quotes, and the readers unescape backslashes and quotes differently.
- **`kpx run` has no MCP tool**: command output could print the value into the chat.
- **The askpass helper of `run` holds no value**: it reads the child's environment and is deleted afterwards.
- **SSH keys and passphrases never touch the disk**: the key goes through stdin, the passphrase through a temporary `SSH_ASKPASS` and the environment.
- **`locate` compares SHA-256 only**: values are neither returned nor logged.
- **Exports and rendered files are written atomically with mode 600**.
- **A username that refers to a password is shown as the raw reference**: otherwise a search would leak the password of another entry, like the reference injection fixed in KeePassXC 2.8.0.
- **KDBX is read directly, not through the KeePassXC browser protocol**: that protocol looks up by URL and needs the unlocked desktop app, which does not suit scripts and host-based entries.

## References
- **Results identify entries by UUID**: KeePassXC allows equal titles, empty ones, and `/` or `}` in them, so a path can be missing or mean several entries.
- **An ambiguous path is an error**: the first match may be the wrong entry to delete.
- **A `#` that cannot be read stops the whole template**: the password with leftover text behind it would look like a valid value.
- **New entries are created empty and then filled**: pykeepass cannot look up a title or user name with both kinds of quotes.

## Settings
- **There is no default database**: a fixed path suits only one person, and a guess could open the wrong file. The former path is only mentioned in the error, never used.
- **The settings file is `~/.config/kpx/config.json` on every platform**: one path is easy to document and find. `XDG_CONFIG_HOME` is not read, because a program started from the desktop may not have the value the shell has, and the CLI and the server would then read different files.
- **It is JSON**: Python reads and writes it without another package, and it has no comments that a rewrite would lose.
- **Permissions are not read from it**: a file shared by all clients would give each of them the permissions meant for one.
- **It describes one database**: when `KPX_DB` names another, the key file and backup folder in it are ignored.
- **`kpx config` and `kpx init` are separate**: a mistyped path must not create a database, and choosing one must not change it.
- **A server without valid settings starts with read-only tools that explain the problem**: clients do not show why a process ended.

## Unlocking
- **The master password is kept by the `keyring` package**: the standard library cannot reach the macOS, Windows and Linux keychains.
- **The key file is tried alone before the keychain**: databases with only a key file stay as fast as before and never cause a keychain prompt. With both, unlocking takes one more key derivation.
- **`keyring` is imported when needed**: importing it takes about 0.3 seconds.

- **The MCP server keeps nothing unlocked by default**: how long secrets stay in memory is for the user to decide. The setting is not read from the settings file, for the same reason as permissions.
- **The time is fixed and not extended by use**: an agent that keeps asking could otherwise hold the database open without end. A timer drops it, because an idle server would keep it until the next call.
- **The kept database is checked against the whole file and the credentials**: size and time can stay the same after a change. Reading and comparing takes under a millisecond for thousands of entries, next to 0.4 seconds for the key derivation.
- **Calls use the kept database one after another**: lxml does not promise that threads can share a document; reading it also attaches Python objects to its nodes, and XPath runs without the interpreter lock. A copy for each call would need more memory, and Python runs this work one after another anyway.
- **Dropping it runs the garbage collector**: a failed call leaves an exception that refers to the database in a cycle, and an idle server would never collect it.

## Lookup
- **No group name has a meaning by itself**: a name such as `Shared` or `Archive` is one person's order, and skipping it silently hides entries.
- **When nothing is found, the answer names the skipped groups with matches**: otherwise an agent concludes that the entry does not exist.
- **`lint` lists only problems by default**: a personal database rarely has notes and tags, and hundreds of paths hide the broken reference.
- **Attributes are read from the XML elements, not through pykeepass**: it puts their names into an XPath expression, where a quote is an error or changes the query.

## Data integrity
- **A missing database is an error, only `init` creates one**: a mistyped path must not look like an empty vault.
- **Existing folders keep their permissions**: the database may be in a shared folder such as Documents.
- **Only KDBX 4 is written**: pykeepass breaks the header hash of KDBX 3.1. New databases do not use `keepassxc-cli db-create`, which creates KDBX 3.1.
- **Saving is refused if the content changed since it was opened**: KeePassXC may have just saved it. The whole content is compared, not the time stamp, which can stay the same; comparing is faster than hashing and keeps the last gap short.
- **Writes hold an operating system lock from opening to saving**: a crash releases it, unlike a lock file whose existence is the lock.
- **The lock file is next to the real database and is never deleted**: programs with different settings must meet at the same file, and deleting it would let two writers hold different locks. KeePassXC uses another name, `.<name>.lock`.
- **pykeepass never writes to the disk itself**: its temporary file has a fixed name, which parallel writers and a user's own `.tmp` file share.
- **The new version is read back before it replaces the database**: this costs one more key derivation per write, but a damaged file never becomes the database.
- **Every write keeps the version before it, limited to 10 in `previous/`**: backups of deletes and edits of several entries are separate and never removed, so a burst of small writes cannot push them out.
- **Those backups are made after every entry is found**: a failed command leaves none.
- **Nothing is deleted for good without `permanent`**: if the recycle bin cannot take it, the command fails, including for the recycle bin itself.
- **A write that changes nothing is not saved**: it would add history and push a useful version out of `previous/`. The file must still be the one that was opened.
- **Import never replaces characters it cannot decode**: a damaged password looks like a valid one, and the original may be deleted afterwards.
- **Import refuses a value that is itself a `kp://` reference**: an outdated spec must not overwrite the real value.
- **Import creates reference targets first**: `{REF}` can then point to an entry of the same import.
- **Edits of several entries resolve every reference first**: if one is missing, nothing changes.
- **The older KeePassXC TOTP format is supported**: entries may use `TOTP Seed` and `TOTP Settings` or a bare secret.

## Log
- **One file per day, opened for each line**: several processes share the log, and renaming an open file fails on Windows.
- **Unexpected errors log only their type and location**: messages of other packages may contain values.

## Code
- **`mcp_server.py` keeps docstrings on tool functions**: the MCP SDK turns them into tool descriptions. They are a specification for the model, not comments. Parameters are described in `mcp_parameters.py`; a test finds missing ones and limits the total size, because every client puts it into each conversation.
- **Every GitHub Action is pinned to a full commit**: a tag can be moved to other code. Dependabot proposes updates.
- **Types are checked for all three platforms**: code behind `sys.platform` is otherwise checked only on the platform that runs the check.
- **The dependency direction is checked with `ast`**: one table does not justify another package.
- **SSH features are refused on Windows**: its agent uses a named pipe instead of `SSH_AUTH_SOCK`, and none of this has been tested there.
