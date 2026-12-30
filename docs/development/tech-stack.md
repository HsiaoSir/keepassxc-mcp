# Tech stack

| Technology | Version | Purpose |
|---|---|---|
| Python | >=3.12 | Runtime |
| uv, uv_build | build backend 0.13 | Packages and builds |
| mcp | >=2.4.1 | MCP server over stdio; brings pydantic, which describes the tool parameters |
| pykeepass | >=4.2 | Reads and writes KDBX 4 |
| pyotp | >=2.12 | TOTP |
| keyring | >=25.7 | System keychain |
| pytest, pytest-xdist | development | Tests, in parallel |
| mypy | development | Type check in strict mode; pykeepass has no types |
| ruff | development | Lint; `UP` finds outdated syntax, `PLW1514` a missing encoding |

`uv.lock` holds the exact versions.

## Rules
- Before adding a package, confirm that the standard library and the current packages cannot do it
- Update this table in the same commit
- Ask before a major upgrade
- After upgrading pykeepass, `tests/integration/test_interoperability.py` must pass; CI runs it with `keepassxc-cli` on Linux
- No deprecated or unmaintained packages
