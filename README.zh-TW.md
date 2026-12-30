# keepassxc-mcp

[English](README.md)

讓 AI agent 與腳本使用你的 KeePassXC 密碼庫：`kpx` 指令與本機 MCP 伺服器，共用同一份核心。

- **預設安全**：MCP 伺服器唯讀且隱藏密碼，由你決定是否開放。
- **只在本機**：直接讀取 `.kdbx` 檔，不連網，也不需要開著 KeePassXC。
- **用到時才取值**：`kpx run` 只把值放進該指令的環境變數，不進對話、指令參數或日誌。

本專案為獨立開發，與 KeePassXC 官方無關。

## 安裝

需要 [uv](https://docs.astral.sh/uv/) 與 Python 3.12 以上，已在 macOS、Linux、Windows 測試。

```sh
uv tool install git+https://github.com/HsiaoSir/keepassxc-mcp
```

## 連接密碼庫

用 `KPX_DB` 指定檔案，再把主密碼存進系統鑰匙圈，只需做一次：

```sh
export KPX_DB=~/Passwords.kdbx
kpx login
kpx doctor
```

使用金鑰檔時另設 `KPX_KEYFILE`。要建立新的密碼庫，執行 `kpx init --password`。全部設定見 [Commands and settings](docs/guides/commands.md#settings)。

## 連接 AI

Claude Code：

```sh
claude mcp add -s user keepassxc -e KPX_DB="$KPX_DB" -- kpx-mcp
```

其他 MCP 工具：以 stdio 執行 `kpx-mcp`，並在環境變數設定 `KPX_DB`。

此時 AI 能查詢條目，但看不到密碼，也不能修改。要開放更多權限：

| 設定 | 效果 |
|---|---|
| `KPX_MCP_REVEAL=1` | 可讀取密碼、TOTP 與附件 |
| `KPX_MCP_WRITE=1` | 可新增、修改、刪除條目 |
| `KPX_MCP_GROUPS=Work,Lab` | 所有工具只能存取這些群組 |

請先讀 [Security](docs/SECURITY.md)：AI 若能執行 shell 指令，這些設定就限制不了它。

## 在終端機使用

```sh
kpx search github
kpx run --env TOKEN='kp://{Web/GitHub}#API_TOKEN' -- ./deploy.sh
kpx host web-1
```

## 文件

全部列在 [docs/](docs/README.md)（英文）。參與開發請執行 `make check`，並先讀[開發總則](AGENTS.md)。

## 授權

[GPL-3.0](LICENSE)
