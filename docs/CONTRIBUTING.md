# Contributing

Bug reports and pull requests are welcome. Report security problems [privately](SECURITY.md#report-a-vulnerability).

## Setup

You need [uv](https://docs.astral.sh/uv/) and Git.

```sh
git clone https://github.com/HsiaoSir/keepassxc-mcp
cd keepassxc-mcp
uv sync
make check
```

`make check` runs the linter, the type check, the unit tests and the integration tests. The tests with `keepassxc-cli` are skipped if it is not installed; the checks on GitHub always run them. Without `make`, for example on Windows:

```sh
uv run ruff check .
uv run mypy
uv run pytest -q -n auto
```

The tests create their own database and keychain in a temporary folder. When you try something by hand, use a database made for it, never your own:

```sh
export KPX_DB=/tmp/kpx-try/test.kdbx KPX_KEYFILE=/tmp/kpx-try/test.key KPX_STATE_DIR=/tmp/kpx-try/state
uv run kpx init
uv run kpx add Web/Shop --username me
```

## Before you change something

- For a larger change, open an issue first
- Look for it in the [open issues](issues/open.md), the [roadmap](roadmap.md) and the [decisions](decisions.md)
- Read the [structure](development/structure.md) before adding or moving files, and the [tech stack](development/tech-stack.md) before adding a package
- The [development rules](../AGENTS.md) apply to people and to AI agents. The one that surprises most: the code has no comments; reasons go into the decisions

## Pull requests

- One topic per pull request, in small commits with a clear message
- Write a test that fails without your change
- Update the documents in the same commit. If a user has to do something after the update, add it to [Upgrading](guides/upgrading.md)
- Never commit databases, keys, passwords or personal paths
- The checks must pass on macOS, Linux and Windows
- Add what users notice to the [changelog](CHANGELOG.md)

Contributions are licensed under the [GPL-3.0](../LICENSE).
