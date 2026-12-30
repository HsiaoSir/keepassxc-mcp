# Upgrading from 1.1

What to change after an update. Everything not listed works as before.

## References and secrets

| Before | Now | What to do |
|---|---|---|
| `ref` in results is `kp://{Group/Title}` | `ref` is `kp://{uuid:<hex>}`, which stays valid when the entry is renamed or moved | Nothing, if you pass the `ref` on unchanged. Read `path` for the readable name |
| A path shared by several entries or groups means the first one | It is an error that lists `uuid:<hex>` of each | Use one of the listed identifiers, or rename the entries |
| `kpx set X --attr KEY=value` and imports remove the protection of `KEY` unless `--protect KEY` is repeated | The attribute keeps its protection | Remove it on purpose with `--unprotect KEY`, or `unprotected` over MCP and in an import spec. Check attributes you changed with 1.1: `kpx get X` shows the value of an unprotected one |
| `protected` ignores names that do not exist | It is an error | Correct the name |
| `kpx run --env NAME=Group/Title` | `--env` and `--askpass` take only `kp://…` or `uuid:…` | Write `NAME='kp://{Group/Title}'` |
| Commands started by `kpx run` inherit `KPX_PASSWORD` | They do not | If such a command calls `kpx` itself, use `kpx login`, or pass the values it needs with `--env` |
| `kp://{A/B}#` followed by a space or sign is read as the password | It is an error, and nothing is written | Remove the `#`, or write the field name. Names with spaces go in braces: `#{API Key}` |
| Text after the closing brace, as in `kpx secret 'kp://{A/B}x'`, is ignored | It is an error | Correct the reference |
| An empty value for `--password -` | It is an error | Use `--password ''` |

New: `--otp -` and `--secret-attr NAME` take secrets without putting them on the command line.
