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

## Host lookup assumes certain group names
- Where: `NON_HOST_GROUPS` in `src/kpx_mcp/lookup/hosts.py`
- Symptom: hosts in groups named `Shared`, `People`, `PKI`, `External` or `Archive` are not found
- Severity: low, `kpx search` finds them
