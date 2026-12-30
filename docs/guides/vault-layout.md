# Vault 結構

| 群組 | 內容 |
|---|---|
| `Shared/<帳密>` | 多台主機共用的帳密，值只存在這裡 |
| `<Site>/<Host>/<登入>` | 一個登入一個條目，標題用人看得懂的名稱（`SSH root`、`Grafana admin`） |
| `People/` | 個人帳號 |
| `SSH Keys/` | 私鑰附件與給 KeePassXC SSH Agent 的 `KeeAgent.settings` |
| `PKI/`、`External/`、`Archive/` | 憑證、外部服務、封存 |

- URL 寫成 `ssh://user@ip:port`
- 共用帳密的條目以 `{REF:U@I:..}`、`{REF:P@I:..}` 指向 `Shared/` 或 `People/`
- 主機層級屬性：`HOSTS`、`HOSTNAME`、`SSH_ALIAS`、`JUMP`（跳板主機的群組路徑）
- 自訂屬性名用 UPPER_SNAKE_CASE
- Tag：`ai-ok`、`readonly`、`rotate-90d`
- 會到期的 token 必須設到期日
