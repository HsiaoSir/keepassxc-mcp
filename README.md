<div align="center">

# keepassxc-mcp

**Let AI agents use your KeePassXC database without handing over your passwords**

[![check](https://github.com/HsiaoSir/keepassxc-mcp/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/HsiaoSir/keepassxc-mcp/actions/workflows/check.yml) [![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776ab)](pyproject.toml) [![Platforms](https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-555)](#platforms) [![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-3fb950)](LICENSE)

**English** · [繁體中文](README.zh-TW.md)

<img src="docs/assets/overview.svg" alt="An AI agent finds entries without seeing passwords. kpx run unlocks your .kdbx file and puts the value into the environment of one command." width="860">

</div>

> [!NOTE]
> Several MCP clients, parallel tool calls and the CLI can write to the same database: they take turns, and a write is refused if KeePassXC saved in the meantime. Each write first keeps the version before it, see [Restore an earlier version](docs/guides/troubleshooting.md#restore-an-earlier-version). Versions up to 1.1.0 do not have this protection. Keep your own backups as well, and read the [limits](docs/SECURITY.md#writing-safely).

## Features

- **Safe defaults:** The agent can search, but cannot read passwords or change anything until you allow it
- **Local only:** Reads your `.kdbx` file directly. No network access, and KeePassXC does not need to be running
- **Values where they are needed:** `kpx run` puts a password into one command's environment, not into the chat or the log
- **Your master password stays safe:** Kept in the system keychain of macOS, Windows or Linux
- **Careful with your data:** Keeps the previous versions, and refuses to save over changes made in KeePassXC

## Quick start

**1. Install** with [uv](https://docs.astral.sh/uv/):

```sh
uv tool install git+https://github.com/HsiaoSir/keepassxc-mcp
```

**2. Connect your database.** The master password is asked once and stored in the system keychain:

```sh
export KPX_DB="$HOME/Passwords.kdbx"
kpx login
kpx doctor
```

**3. Connect your agent.** For Claude Code:

```sh
claude mcp add -s user keepassxc -e KPX_DB="$KPX_DB" -- kpx-mcp
```

Then ask: *“Which accounts do I have for GitHub?”*

<details>
<summary><b>Claude Desktop, Cursor and other MCP clients</b></summary>

Add this to the client's MCP configuration. If the client does not find `kpx-mcp`, use its full path from `which kpx-mcp` (`where kpx-mcp` on Windows).

```json
{
  "mcpServers": {
    "keepassxc": {
      "command": "kpx-mcp",
      "env": { "KPX_DB": "/path/to/Passwords.kdbx" }
    }
  }
}
```

</details>

<details>
<summary><b>Windows, key files and new databases</b></summary>

- **Windows PowerShell**: use `$env:KPX_DB = "$HOME\Passwords.kdbx"` instead of `export`, and `$env:KPX_DB` in step 3.
- **Key file**: set `KPX_KEYFILE` next to `KPX_DB`, in the shell and in the MCP configuration.
- **New database**: run `kpx init --password` instead of `kpx login`.

</details>

## Permissions

Set these in the environment of the MCP server:

| Setting | The agent can |
|---|---|
| *none* | Search entries: titles, usernames, URLs, notes and tags |
| `KPX_MCP_REVEAL=1` | Also read passwords and TOTP codes |
| `KPX_MCP_WRITE=1` | Also add, change and delete entries |
| `KPX_MCP_FILES=1` and `KPX_MCP_FILE_DIRS=/path/to/project` | Also use files, only in these directories: render templates, import, export |
| `KPX_MCP_GROUPS=Work,Lab` | Do any of this only in these groups |

> [!IMPORTANT]
> These settings do not restrict an agent that can run shell commands: it could call `kpx secret` itself. Read [Security](docs/SECURITY.md) before you connect one.

## Command line

```sh
kpx search github                                                       # find entries
kpx run --env TOKEN='kp://{Web/GitHub}#API_TOKEN' -- ./deploy.sh        # use a value
kpx render app.env.tpl app.env --format shell                           # fill a template
kpx host web-1                                                          # find the logins of a host
kpx lint                                                                # broken references, reused and expired secrets
```

`kp://{Group/Title}#field` points to a value, so scripts and templates can be shared without secrets. See [Commands and settings](docs/guides/commands.md). Updating from 1.1? Read [Upgrading](docs/guides/upgrading.md).

## Platforms

| | macOS | Linux | Windows |
|---|:---:|:---:|:---:|
| MCP server and CLI | ✅ | ✅ | ✅ |
| `kpx ssh-add`, `kpx run --askpass` | ✅ | ✅ | — |

Requires Python 3.12 or later. Writing needs a KDBX 4 database.

## Documentation

[Security](docs/SECURITY.md) · [Commands and settings](docs/guides/commands.md) · [Troubleshooting](docs/guides/troubleshooting.md) · [Bulk import](docs/guides/bulk-import.md) · [All documents](docs/README.md)

To contribute, run `make check` and read the [structure](docs/development/structure.md) and the [development rules](AGENTS.md) (in Chinese).

## License

[GPL-3.0](LICENSE). An independent project, not affiliated with or endorsed by the KeePassXC team.
