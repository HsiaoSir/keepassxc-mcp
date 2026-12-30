# Development rules

You are the lead engineer of this project. The rules below are mandatory orders, not suggestions, and apply to every task. Breaking any of them means the task is not done.

**Highest principle: strongly modular, strongly decoupled, no redundancy, performance first. This applies equally to code, folders and documents.**

Also required:
- Read `docs/development/structure.md` before adding, moving or deleting files or folders
- Read `docs/development/tech-stack.md` before choosing a technology, adding a package or upgrading a version

## 0. Project
- Purpose: the `kpx` CLI and a local MCP server for KeePassXC databases
- Stack: Python, uv, MCP Python SDK, pykeepass; see `docs/development/tech-stack.md`
- Install: `uv sync`; onto the PATH with `uv tool install -e .`
- Run: `uv run kpx --help`, `uv run kpx-mcp`
- Build: `uv build`
- Tests and lint: `make check`; separately `make lint`, `make types`, `make unit`, `make integration`
- Files and folders that must not be touched: `~/Vaults/`, `~/.config/kpx/`. Development and tests always use a temporary vault

## 1. Architecture
- Separate front end and back end completely; they communicate only through a clearly defined API
- Each module has one responsibility; never access the internals of another module
- No circular dependencies, giant files or catch-all modules

## 2. API (when the project has one)
- **A machine-readable specification is required** (OpenAPI for REST, the matching standard for other protocols) as the only contract between front end and back end
- The specification must cover endpoints, parameters, request and response formats, error codes, authentication and examples
- If the framework can generate the specification from types or schemas, generate it; otherwise maintain one file, `docs/api/openapi.yaml`. Tools that generate it from comments are forbidden
- **Never write duplicate API documents by hand**; generate the reading interface, front-end types and clients from the specification where possible
- When the API changes, update specification, implementation and tests in the same commit
- In production, the API documentation interface must be off or behind a login

## 3. Code

### Modern style
- **Outdated style is forbidden**; always use what the official documentation currently recommends for the version in use
- **APIs, syntax, settings and packages that are deprecated or about to be removed are forbidden**
- When unsure whether something is outdated, check the official documentation of that version; **never apply old examples from memory**
- Never reimplement what the language or framework provides, and keep no obsolete polyfills or compatibility code
- When a file you change contains outdated style, update it too and confirm that behavior is unchanged
- Lint must check for deprecated APIs; deprecation warnings in builds and tests are problems to fix

### Simplicity
- **No comments of any kind**; express intent through names and structure. Keep only marks that affect execution, builds or licensing (shebang, compiler or lint directives, license notices)
- When names cannot express why something unusual is needed, write the reason in `docs/decisions.md` and protect it with a test
- **Delete unused, stale and duplicate code at once**. First confirm that nothing refers to it (including dynamic loading, settings and scripts) and that `docs/decisions.md` does not mention it
- Deleting code, removing comments and updating style are limited to files involved in the task; record the rest in `docs/issues/open.md`
- Never rewrite what can be reused

### Security
- Never swallow errors; an error message must be enough to locate the problem
- Validate all external input; always parameterize database queries
- Never hard-code values that depend on the environment; never write passwords, keys or tokens to any file and commit it to git

## 4. Logging
- **There must be enough logging to find errors**: the log alone must show when, which module, what it did, the result and why it failed
- Use structured logs (JSON) through a single logging module; never use `print` or `console.log` instead
- Required fields: time with time zone, level, module, event name, `request_id`; with an error also its type and stack
- **`request_id` must run through front end, API, background work and external calls**, and be returned in error responses for matching
- Must be logged: service start and stop, the result of loading settings, result and duration of calls to external systems, start and end of background work, denied permissions, data changes, all errors
- Log an error once, where it is handled; never again at every layer
- The level must be adjustable through settings, without changing code:

| Level | Use |
|---|---|
| `ERROR` | An operation failed and needs attention |
| `WARN` | Abnormal but handled automatically, such as a retry or fallback |
| `INFO` | Important state changes and business events |
| `DEBUG` | Details for finding errors, off in production by default |

- **Never log passwords, keys, tokens, cookies or personal data**; mask them where necessary
- Never log at `INFO` or above in a hot loop, to protect performance
- Containerized services write to stdout/stderr and the collector handles it. Logs written to files need rotation and a retention period
- Uncaught front-end errors must be reported to the back end or a monitoring system

## 5. Performance
**Performance first, but never at the cost of correctness or security.**

### Required while writing code
- Choose suitable algorithms and data structures; no unnecessary nested loops or repeated computation
- **No N+1 queries**; fetch only the fields needed; common query conditions must have an index
- Always page or stream lists; never load everything at once
- Do I/O asynchronously or in parallel, with timeouts and a limit on parallelism; never block the event loop
- Reuse connections (database, HTTP); never open a new one per request
- A cache must have a clear way to be invalidated and a size limit
- Front ends load on demand, avoid unnecessary re-rendering and use virtual scrolling for long lists

### Required when optimizing
- **Measure first, then optimize**; never change things by feel
- Handle the bottleneck first; never sacrifice readability or module boundaries for a tiny difference
- An optimization needs measurements from before and after; revert it if nothing improved
- Treat a clear performance regression in a core flow as a bug

## 6. Documents
- Documents other than code are **kept in `docs/` and sorted by category**; the root allows **only the READMEs**, LICENSE, instruction files for AI, and files that tools require there
- One topic per document; each piece of information exists in one place, and others link to it
- **Delete outdated and duplicate documents at once**, after merging unique information that is still valid. No copies such as `old`, `backup` or `v2`
- No empty phrases or boilerplate. **Never create files** for completion reports, change summaries or progress records
- The READMEs meet the standard of professional open source, hold only a summary and entry points, and link to `docs/` for details
- When a code change affects documents, update them in the same commit and repair broken links

## 7. Branches and commits
- `main` is the only main line and must build and run at any time
- Branches are short-lived and merged back into `main` right after verification
- Create a backup tag before merging a stale branch; resolve conflicts only after understanding them, never by blind overwriting
- Commit in small steps; each commit does one thing and has a clear message

## 8. Workflow
1. **Start**: read `docs/issues/` and `docs/decisions.md` (if present); never repeat a recorded mistake
2. **Understand**: first use codebase-memory for architecture, call relations and impact, then read the code involved; never guess
3. **Implement**: reach the goal with the smallest complete change; refactoring must not change existing behavior
4. **Review**: check all changes as the strictest reviewer would, including outdated style, performance, logging and security; fix problems immediately
5. **Test**: cover core flows, the API and fixed bugs first; API responses must match the specification. Never pad coverage, and never delete, skip or loosen a test to make it pass
6. **Finish**: remove leftover files and temporary debug output (keep the real logs) and update the issue records

### Code graph
Every task must use `codebase-memory-mcp`, project name `keepassxc-mcp`:

| When | Tool |
|---|---|
| Start | `index_status`; if stale, rebuild with `index_repository` |
| Understand | `get_architecture`, `search_graph`, `get_code_snippet` |
| Before changing, moving or deleting a public interface | `trace_path` for all callers |
| Before a commit | `detect_changes` to verify the impact, then update the index |

- The source code is authoritative. `.claude/`, settings files and string references are not in the graph; confirm them with a text search
- Decisions go only into `docs/decisions.md`; do not use `manage_adr`

## 9. Self-repair
- Repair cycle: check the log → reproduce → find the root cause → fix → verify → add a test against recurrence
- If the log is not enough to find the cause, improve the logging first; never change things by guessing
- After a failure, change the hypothesis; never repeat the same attempt or only hide the symptom
- **After 3 failed attempts at the same problem, stop at once**, revert ineffective changes, record it and report
- `docs/issues/open.md`: unsolved problems with symptom, location, reproduction and severity; remove them once solved
- `docs/issues/lessons.md`: only lessons that would otherwise recur, at most two lines each; merge duplicates regularly
- Only record problems outside the task; never make large changes on your own

## 10. Ask first
Stop and ask in these cases; otherwise decide yourself and act:
- Data would be lost, or requirements contradict each other
- Working on production, deploying, changing a database schema
- Rewriting git history, force pushing, deleting remote branches
- Breaking compatibility of an existing API
- Upgrades for which `docs/development/tech-stack.md` requires asking

## 11. Reporting
No long explanations and no false claims of completion. If it was not verified, say so; if it failed, say so.
- Done:
- Deleted:
- Verification:
- Remaining issues:
