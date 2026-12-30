# Roadmap

Nothing here has been started. Remove an item in the commit that completes it.

## 1.2

### Remove old backups
- Now: every delete, import and bulk edit adds a full copy of the database, and none is ever removed (`backup` in `src/kpx_mcp/storage/vault.py`). Only `previous/` is limited
- Add `KPX_BACKUP_RETENTION_DAYS`, default `90`; `0` keeps everything
- Always keep the newest 10, whatever their age: a burst of deletes must not push out the good copies
- Delete only files that match the full backup name of this database, and take the age from the name: `shutil.copy2` keeps the modification time of the database
- A failed cleanup is logged as a warning and does not stop the operation
- Tests: old and new files, the minimum of 10, a similar name of another database, unrelated files, `0`

### Turn off lint rules
- Now: a personal database without notes and tags is listed almost entirely (`src/kpx_mcp/lookup/lint.py`)
- Add `KPX_LINT_SKIP=missing_notes,missing_tags`, `kpx lint --skip RULE` and a `skip` parameter on `kp_lint`
- An unknown rule name is an error that lists the valid ones
- The report leaves out skipped rules and names them under `skipped`
- To decide: whether the notes, tags and URL rules are off by default

### Find accounts by website
- Add `kpx website <domain or URL>` and `kp_website`, which needs no extra permission. The name avoids `site`, which means a location in `kp_host`
- Compare host names by label, never by substring: `notgithub.com` must not match `github.com`. Ignore `www.`
- Order and label the matches: `exact`, `subdomain`, `parent`
- Read the URL field, also without a scheme, and the `KP2A_URL` attributes that KeePassXC uses for additional URLs
- When no URL matches, fall back to titles and label the match `title`
- Use `visible_entries`, so that `KPX_MCP_GROUPS` applies

## Publish to PyPI

After 1.2.

- Rename the distribution from `kpx-mcp` to `keepassxc-mcp` in `pyproject.toml`; the commands `kpx` and `kpx-mcp` stay. `src/kpx_mcp/lookup/doctor.py` reads the version by distribution name
- The name was free on 2026-12-30
- The owner creates the PyPI account and a trusted publisher for this repository, so that no token is stored
- Add a release workflow that builds and publishes on a version tag, after the checks pass
- Use absolute image and document links in the README, because PyPI does not resolve relative ones
- Change the install command in both READMEs to `uv tool install keepassxc-mcp`
