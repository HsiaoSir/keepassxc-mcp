# keepassxc-mcp

[繁體中文](README.zh-TW.md)

Use your KeePassXC database from AI agents and scripts: a `kpx` command line tool and a local MCP server that share one core.

- **Safe by default**: the MCP server is read-only and hides secret values until you allow more.
- **Local**: it reads the `.kdbx` file directly. No network access, and KeePassXC does not need to be running.
- **Values only at the moment of use**: `kpx run` puts them in one command's environment, not in the chat, the arguments or the log.

This is an independent project, not affiliated with or endorsed by the KeePassXC team.

## Install

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12 or later. Tested on macOS, Linux and Windows.

```sh
uv tool install git+https://github.com/HsiaoSir/keepassxc-mcp
```

## Connect a database

Point `KPX_DB` at your file, then store the master password in the system keychain once:

```sh
export KPX_DB=~/Passwords.kdbx
kpx login
kpx doctor
```

With a key file, set `KPX_KEYFILE` too. To start with a new database, run `kpx init --password`. All settings are in [Commands and settings](docs/guides/commands.md#settings).

## Connect an AI agent

Claude Code:

```sh
claude mcp add -s user keepassxc -e KPX_DB="$KPX_DB" -- kpx-mcp
```

Other MCP clients: run the command `kpx-mcp` over stdio with `KPX_DB` in its environment.

The agent can now find entries but cannot read values or change anything. Allow more with:

| Setting | Effect |
|---|---|
| `KPX_MCP_REVEAL=1` | Read passwords, TOTP codes and attachments |
| `KPX_MCP_WRITE=1` | Add, change and delete entries |
| `KPX_MCP_GROUPS=Work,Lab` | Limit every tool to these groups |

Read [Security](docs/SECURITY.md) first: these settings do not restrict an agent that can also run shell commands.

## Use from the shell

```sh
kpx search github
kpx run --env TOKEN='kp://{Web/GitHub}#API_TOKEN' -- ./deploy.sh
kpx host web-1
```

## Documentation

Everything is listed in [docs/](docs/README.md). To contribute, run `make check` and read the [development rules](AGENTS.md) (in Chinese).

## License

[GPL-3.0](LICENSE)
