# Structure

```
src/kpx_mcp/
  cli.py                    kpx command: arguments and output only
  mcp_server.py             MCP tools and their permissions
  mcp_parameters.py         descriptions of tool parameters
  lookup/                   reading, search, groups, hosts, lint, doctor
  editing/                  add, change, delete, attachments
  importing/                bulk import from a locator spec
  locating/                 whether file contents are already stored
  injection/                hands values to files, commands and ssh-agent
  storage/                  opening, keeping unlocked for MCP, locking, safe saving and backing up, credentials, private files, saving settings, limits for files over MCP
  integrations/keychain.py  system keychain
  integrations/process.py   environment of child processes
  integrations/ssh_agent/   ssh-add and KeeAgent settings
  entries/                  references, group scope, fields, attributes, secret names, TOTP, password generation; works on an open database
  settings_file.py          reads the settings file
  config.py errors.py log.py
tests/
  unit/                     no database
  integration/              temporary database and in-memory keychain
docs/
  README.md                 index
  assets/                   README images
  SECURITY.md               protection and reporting
  guides/                   queries, commands, layout, import, upgrading, troubleshooting
  development/              structure, tech stack
  CONTRIBUTING.md           how to contribute
  CHANGELOG.md              changes of each version
  issues/                   open issues, lessons
  decisions.md              reasons
  roadmap.md                planned work
.claude/skills/             instructions for agents
.github/workflows/          checks on macOS, Linux and Windows, types, keepassxc-cli
.github/dependabot.yml      monthly updates of packages and actions
```

## Dependency direction

Entry points → features (`lookup`, `editing`, `importing`, `locating`, `injection`) → `storage` → `integrations`, `entries` → `config`, `settings_file`, `errors`, `log`

- Among features, only `importing` may use `editing` and `lookup`
- `tests/unit/test_dependencies.py` checks this; update `ALLOWED` there when adding a module

## Rules
- Entry points do not touch the database, `entries/` opens no files
- Every lookup of entries or groups goes through `find_entry`, `find_group` or `visible_entries`, which apply the group limit
- Attributes are read and changed only through `entries/attributes.py`
- Only `storage/` writes the database; changes go through `vault(write=True)`, never nested
- What `vault()` returns is used only inside its `with` block and never changed without `write=True`: calls of the MCP server may share it
- Every path that an MCP tool receives goes through `allowed_path`
- `config.py` is the only place that reads the environment and the settings file
- A new external system goes into `integrations/`
- Child processes get their environment from `child_environment`, which leaves out the master password
- Commands, tool names and parameters stay backward compatible; list every exception in `docs/guides/upgrading.md`
- The Python package uses underscores; other files and folders use lower case with hyphens
- Split a folder with more than about 15 files or mixed duties; create no empty ones
- The root holds only READMEs, the license, agent instructions and files that tools require there
- Update this file in the commit that adds or moves a folder
- Databases, keys and backups never enter the repository
