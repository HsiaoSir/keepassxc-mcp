# Vault layout

Any database works. `kp_host` and `kpx lint` give the best results with this layout:

| Group | Content |
|---|---|
| `Shared/<credential>` | Credentials used by several hosts; the value exists only here |
| `<Site>/<Host>/<login>` | One entry per login with a readable title (`SSH root`, `Grafana admin`) |
| `People/` | Personal accounts |
| `SSH Keys/` | Private keys as attachments, with `KeeAgent.settings` for the KeePassXC SSH agent |
| `PKI/`, `External/`, `Archive/` | Certificates, external services, retired entries |

The names are examples; none is special. To leave groups out of the host lookup, run `kpx config --host-skip-group Archive`.

- Write URLs as `ssh://user@ip:port`; an address without a scheme works too
- Entries that use a shared credential point to it with `{REF:U@I:..}` and `{REF:P@I:..}`
- Host attributes: `HOSTS`, `HOSTNAME`, `SSH_ALIAS`, `JUMP` (group path of the jump host)
- Attribute names use UPPER_SNAKE_CASE
- Tags such as `readonly` or `rotate-90d`
- Set an expiry date on tokens that expire
