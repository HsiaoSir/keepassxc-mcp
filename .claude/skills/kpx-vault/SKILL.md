---
name: kpx-vault
description: Get passwords, keys, tokens or other credentials from the user's KeePassXC database for ssh, scripts, config files or .env files, or check a folder for secrets that are not stored yet. Use before reading any credential from a document or a file.
---

# kpx vault

Values come from the database at the moment of use. Never print them, put them in argv, or write them to files, git, memory or logs.

If a command says that no database is configured, show the user the command from the message; do not guess a path. `kpx doctor` shows which database is used and where each setting comes from.

## Find (no values returned)
- `kpx host <name|IP|website|ssh alias> [--site SITE]`: logins of a host; `--site` takes one of the returned `sites`. When nothing is found, follow the `hint`
- `kpx search '<words>'`: words may match in any field; use the returned `ref` as is (`kp://{uuid:…}`, one exact entry) · `kpx get '<Group/Title>'` (field and attachment names)
- `kpx groups [<group>]`: groups and how many entries each holds

## Use
`G/T` stands for a group and title; a returned `ref` works in its place. If a path matches several entries, take one of the listed `uuid:`. Field names with spaces: `#{API Key}`.

| Need | Command |
|---|---|
| Env vars for a command | `kpx run --env DB_PW='kp://{G/T}' --env KEY='kp://{G/T}#API_KEY' -- cmd` |
| ssh/sudo password, one or many hosts | `kpx run --askpass 'kp://{G/T}' -- ./loop.sh` (unlocks once for the whole loop; not on Windows) |
| .env file | Prefer `kpx run`. Else `kpx render tpl out --format shell` (for `source`) or `--format dotenv` (for dotenv libraries); mode 600, delete after use |
| Other config file | `kpx render tpl out --format raw` (no quoting) |
| Store secrets | `kpx add 'G/T' --password - --otp - --secret-attr API_KEY` (asks, or one per line on stdin; never `--attr` for a secret) |
| One value in a script | `kpx secret 'kp://{G/T}#FIELD' --raw` |
| TOTP | `kpx totp 'G/T'` |
| SSH key | `kpx ssh-add 'G/T'` (into ssh-agent, 1 h; not on Windows) |

Every `kpx` call unlocks the database again, which can take seconds. Do not call `kpx secret` in a loop or from an askpass script; use one `kpx run`.

## Audit
- `kpx locate <dir> -r --problems`: secrets not stored yet, private keys, broken references (paths and line numbers only)
- `kpx lint`: broken references, reused and expired secrets; `--hygiene` also lists entries without notes, tags or URL
