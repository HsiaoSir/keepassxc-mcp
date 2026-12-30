# Open issues

## MCP connection times out under heavy load
- Where: startup of `src/kpx_mcp/mcp_server.py`
- Symptom: importing `mcp` takes 15 to 25 seconds, close to the 30-second limit of Claude Code
- Reproduce: start Claude Code with a load average above 100
- Severity: low, the `kpx` CLI still works

## KeeAgent settings do not escape attachment names
- Where: `src/kpx_mcp/integrations/ssh_agent/keeagent.py`
- Symptom: an attachment name with `&` or `<` produces invalid XML
- Reproduce: import a key attachment named `a&b` with `ssh_agent`
- Severity: low

## A failed MCP call holds the unlocked database longer than needed
- Where: `tool` in `src/kpx_mcp/mcp_server.py`, without `KPX_MCP_CACHE_SECONDS`
- Symptom: the exception refers to the database in a cycle, so an idle server keeps it in memory until the next garbage collection
- Reproduce: keep a `weakref` to the `PyKeePass` object, call `kp_get_entry` with an unknown entry and wait
- Severity: low, the memory of the server must be readable
