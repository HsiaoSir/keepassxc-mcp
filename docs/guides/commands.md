# 指令與工具

CLI `kpx` 與 MCP 伺服器 `kpx-mcp` 共用同一份核心，輸出 JSON。

| MCP | CLI | 用途 |
|---|---|---|
| kp_search | `kpx search` | 找條目，比對標題、帳號、URL、備註、路徑、tag、屬性名與未保護的屬性值，不回傳祕密 |
| kp_host | `kpx host` | 以 IP、名稱、SSH alias 或群組查主機，依 `<Site>/<Host>` 分組，標出跨站點重複的 IP |
| kp_get_entry | `kpx get` | 單一條目的中繼資料、`{REF}` 目標與到期日，不回傳祕密 |
| kp_get_secret | `kpx secret` | 取一個欄位的值，會解開 `{REF}` |
| kp_add / kp_set / kp_delete | `kpx add/set/rm` | 寫入；`{"ref": path}` 存成 KeePassXC 欄位參照 |
| kp_totp | `kpx totp` | 目前的 TOTP 碼 |
| kp_attachment_import/export | `kpx attach/export` | 附件匯入、匯出（匯出檔權限 600） |
| kp_ssh_add | `kpx ssh-add` | 私鑰經 stdin 交給 `ssh-add -t 3600 -`，優先使用 KeeAgent.settings 指定的附件 |
| kp_render_env | `kpx render` | 把 `kp://` 範本渲染成權限 600 的檔 |
| kp_import_spec | `kpx import` | 依定位規格批次建立或更新，見[批次匯入](bulk-import.md) |
| kp_lint | `kpx lint` | 斷掉的參照、重複的祕密、缺備註／tag／URL、已到期與將到期 |
| kp_locate | `kpx locate PATH… [-r] [--problems]` | 檔案或 `.env` 的值是否已入庫、在哪個條目；找出未入庫的祕密、私鑰與斷掉的 `kp://` 參照。只回傳路徑與行號 |
| 無 | `kpx run [--env NAME=kp://…] [--askpass kp://…] -- CMD…` | 把值放進指令的環境變數後執行，整個過程只開一次 vault；`--askpass` 回答所有 ssh／sudo 密碼提示 |
| 無 | `kpx doctor` | 檢查設定、權限、密碼庫與工具 |

## 參照格式

- `Group/Sub/Title`
- `kp://Group/Sub/Title`
- `kp://{Path With Spaces/Title}#field`
- `uuid:<hex>`

`field` 可為 `password`（預設）、`username`、`url`、`notes`、`otp`、`totp` 或自訂屬性名。讀取時最多解開 5 層 `{REF}`。

## 環境變數

| 變數 | 預設值 |
|---|---|
| `KPX_DB` | `~/Vaults/ai.kdbx` |
| `KPX_KEYFILE` | `~/.config/kpx/ai.key` |
| `KPX_PASSWORD` | 未設定，只用金鑰檔 |
| `KPX_BACKUP_DIR` | `<vault 目錄>/backups` |
| `KPX_STATE_DIR` | `~/.local/state/kpx`，存放操作紀錄 |
| `KPX_LOG` | `<KPX_STATE_DIR>/operations.log` |
| `KPX_LOG_LEVEL` | `INFO`，可用 `DEBUG`、`INFO`、`WARN`、`ERROR` |
| `KPX_LOG_RETENTION_DAYS` | `365` |

## 操作紀錄

JSON lines，每日輪替成 `operations.log.YYYY-MM-DD`，超過保存天數的檔自動刪除。只記名稱與路徑，不記值。

查法見[除錯](troubleshooting.md)。
