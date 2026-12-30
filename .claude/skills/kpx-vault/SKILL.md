---
name: kpx-vault
description: Get passwords, keys, SNMP communities or API keys from the KeePassXC vault (~/Vaults/ai.kdbx) for ssh, Ansible, scripts or .env files, or check a folder for secrets not yet in the vault. Use before reading any credential from Markdown or a file.
---

# kpx vault

Values come from the vault at the moment of use. Never print them, put them in argv, or write them to files, git, memory or logs.

## Find (no values returned)
- `kpx host <name|IP|ssh alias> [--site SFO|LON|AMS]`: entries for a host
- `kpx search '<words>'`: words may match in any field; use the returned `ref` as is · `kpx get '<Group/Title>'` (field and attachment names)

## Use
| Need | Command |
|---|---|
| ssh/sudo over many hosts | `kpx run --askpass 'kp://{Shared/Linux admin}' -- ./loop.sh` (one vault read for the whole loop) |
| Env vars for a command | `kpx run --env DB_PW='kp://{G/T}' --env KEY='kp://{G/T}#API_KEY' -- cmd` |
| Config / .env file | `kpx render tpl out` (mode 600; delete after use) |
| One value in a script | `kpx secret 'kp://{G/T}#FIELD' --raw` |
| TOTP | `kpx totp '<G/T>'` |
| SSH key | `kpx ssh-add '<SSH Keys/name>'` (stdin, 1 h) |

Avoid an askpass script that calls `kpx secret` itself: it runs once per login, about 5 s each.

## Audit
- `kpx locate <dir> -r --problems`: unvaulted secrets, private keys, broken refs (paths and line numbers only)
- `kpx lint`: vault hygiene
