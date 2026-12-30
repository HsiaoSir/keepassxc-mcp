---
name: kpx-vault
description: Get passwords, keys, SNMP communities or API keys from the KeePassXC vault for ssh, Ansible, scripts or .env files, or check a folder for secrets not yet in the vault. Use before reading any credential from Markdown or a file.
---

# kpx vault

Values come from the vault at the moment of use. Never print them, put them in argv, or write them to files, git, memory or logs.

## Find (no values returned)
- `kpx host <name|IP|ssh alias> [--site SFO|LON|AMS]`: entries for a host
- `kpx search '<words>'`: words may match in any field; use the returned `ref` as is (`kp://{uuid:…}`, one exact entry) · `kpx get '<Group/Title>'` (field and attachment names)

## Use
`G/T` stands for a group and title; a returned `ref` works in its place. If a path matches several entries, take one of the listed `uuid:`. Field names with spaces: `#{API Key}`.

| Need | Command |
|---|---|
| ssh/sudo over many hosts | `kpx run --askpass 'kp://{Shared/Linux admin}' -- ./loop.sh` (one vault read for the whole loop) |
| Env vars for a command | `kpx run --env DB_PW='kp://{G/T}' --env KEY='kp://{G/T}#API_KEY' -- cmd` |
| .env file | Prefer `kpx run`. Else `kpx render tpl out --format shell` (for `source`) or `--format dotenv` (for dotenv libraries); mode 600, delete after use |
| Other config file | `kpx render tpl out --format raw` (no quoting) |
| Store secrets | `kpx add 'G/T' --password - --otp - --secret-attr API_KEY` (asks, or one per line on stdin; never `--attr` for a secret) |
| One value in a script | `kpx secret 'kp://{G/T}#FIELD' --raw` |
| TOTP | `kpx totp '<G/T>'` |
| SSH key | `kpx ssh-add '<SSH Keys/name>'` (stdin, 1 h) |

Avoid an askpass script that calls `kpx secret` itself: it runs once per login, about 5 s each.

## Audit
- `kpx locate <dir> -r --problems`: unvaulted secrets, private keys, broken refs (paths and line numbers only)
- `kpx lint`: vault hygiene
