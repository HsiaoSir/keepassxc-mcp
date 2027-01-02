# Changelog

Versions follow [Semantic Versioning](https://semver.org): a new major version may need changes on your side.

## 2.1.0 - 2027-01-02

No breaking changes. [Upgrading](guides/upgrading.md) has the command.

### Added

- `KPX_MCP_CACHE_SECONDS` lets the MCP server keep the database unlocked for up to 15 minutes, so that repeated reads are faster. It is off by default; read [what it costs](SECURITY.md#keeping-the-database-unlocked) first ([#9])

### Changed

- Search, host lookup, `lint` and `locate` check each group once instead of once per entry, which is faster in large databases ([#9])

## 2.0.0 - 2026-12-30

**Update if you use 1.1.0 or earlier.** In those versions, two writes at the same time, for example from two MCP clients or parallel tool calls, can damage or lose the whole database. 2.0.0 fixes this ([#2]).

### Breaking changes

[Upgrading](guides/upgrading.md) has the steps, and each change with its replacement.

- There is no default database or key file. Choose one with `kpx config` ([#5])
- Tools that use files are off until `KPX_MCP_FILES` and `KPX_MCP_FILE_DIRS` allow them, and `kp_render_env` does not overwrite by default ([#4])
- `ref` names an entry by its identifier, and a path shared by several entries is an error ([#3])
- `kpx run --env` and `--askpass` take only references, and the command does not receive `KPX_PASSWORD` ([#3])
- Changed attributes keep their protection ([#3])
- Rendering a `.env` file with special characters needs `--format` ([#4])
- With `KPX_MCP_GROUPS`, references to other groups are neither followed nor written ([#4])
- `kpx doctor` exits with 1 if a check fails, `lint` lists only real problems, and the host lookup skips no group by itself ([#6])
- An import stops at a file that does not fit its encoding ([#6])

### Added

- Settings file shared by the CLI, scripts and MCP servers; `kpx config`; `kpx doctor` shows where each setting comes from ([#5])
- `kpx groups` and `kp_groups` ([#6])
- `--otp -` and `--secret-attr` keep secrets out of the command line, and a warning when an unprotected attribute looks like a secret ([#3])
- `shell`, `dotenv` and `raw` formats for rendered files ([#4])
- `encoding` for imported files ([#6])
- The last 10 versions of the database are kept in `previous/` ([#2])
- A description for every parameter of the MCP tools ([#6])

### Fixed

- Writes take turns, are read back before they replace the database, and are refused if another program saved in between ([#2])
- A `kp://` reference that cannot be read is an error instead of the password with text behind it ([#3])
- Titles and user names with both kinds of quotes can be added ([#3]), and an attribute name with a quote no longer breaks every search ([#6])
- Attachment names cannot lead out of the chosen folder ([#4])
- The MCP server starts and explains the problem if its settings are missing or wrong ([#5])
- Hosts are found if their URL has no `https://` ([#6])
- Importing or setting the same values again adds no history ([#6])

## 1.1.0 - 2026-12-30

### Breaking changes

- The MCP server is read-only and hides values until `KPX_MCP_WRITE` or `KPX_MCP_REVEAL` allows more
- A missing database is an error; only `kpx init` creates one

### Added

- `kpx login` keeps the master password in the system keychain
- `KPX_MCP_GROUPS` limits the server to some groups
- Support for Windows
- English documentation, and the GPL-3.0 license

### Changed

- The log uses one file per day
- Existing folders keep their permissions

## 1.0.0 - 2026-12-30

First release: the `kpx` command and an MCP server with search, host lookup, editing, bulk import, rendered templates, `kpx run`, ssh-agent support, TOTP, `locate`, `lint` and `doctor`.

[#2]: https://github.com/HsiaoSir/keepassxc-mcp/pull/2
[#3]: https://github.com/HsiaoSir/keepassxc-mcp/pull/3
[#4]: https://github.com/HsiaoSir/keepassxc-mcp/pull/4
[#5]: https://github.com/HsiaoSir/keepassxc-mcp/pull/5
[#6]: https://github.com/HsiaoSir/keepassxc-mcp/pull/6
[#9]: https://github.com/HsiaoSir/keepassxc-mcp/pull/9
