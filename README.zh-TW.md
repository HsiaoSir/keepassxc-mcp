<div align="center">

# keepassxc-mcp

**讓 AI 使用你的 KeePassXC 密碼庫，而不必交出密碼**

[![check](https://github.com/HsiaoSir/keepassxc-mcp/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/HsiaoSir/keepassxc-mcp/actions/workflows/check.yml) [![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776ab)](pyproject.toml) [![Platforms](https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-555)](#支援平台) [![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-3fb950)](LICENSE)

[English](README.md) · **繁體中文**

<img src="docs/assets/overview.zh-TW.svg" alt="AI 可以查詢條目但看不到密碼；kpx run 解鎖你的 .kdbx 檔，把密碼只放進單一指令的環境變數。" width="860">

</div>

> [!NOTE]
> 多個 MCP client、平行工具呼叫與 CLI 可以寫入同一個密碼庫：它們會輪流寫入；若 KeePassXC 在這段期間存過檔，寫入會被拒絕。每次寫入前都會保留上一版，見 [Restore an earlier version](docs/guides/troubleshooting.md#restore-an-earlier-version)。1.1.0 和更早的版本沒有這項保護。仍請自行備份，並先了解[限制](docs/SECURITY.md#writing-safely)。

## 特色

- **預設安全**：AI 可以查詢，但在你開放之前，看不到密碼也不能修改
- **只在本機**：直接讀取 `.kdbx` 檔，不連網，也不需要開著 KeePassXC
- **密碼只到需要的地方**：`kpx run` 把密碼放進單一指令的環境變數，不進對話或日誌
- **主密碼有妥善保管**：存放在 macOS、Windows 或 Linux 的系統鑰匙圈
- **謹慎對待資料**：寫入前保留上一版；KeePassXC 剛存過的變更不會被蓋掉

## 快速開始

**1. 安裝**，使用 [uv](https://docs.astral.sh/uv/)：

```sh
uv tool install git+https://github.com/HsiaoSir/keepassxc-mcp@v2.0.0
```

**2. 選擇密碼庫。** 位置只需設定一次，指令與所有 MCP 工具共用；主密碼也只需輸入一次，會存進系統鑰匙圈：

```sh
kpx config ~/Passwords.kdbx
kpx login
kpx doctor
```

**3. 連接 AI。** 以 Claude Code 為例：

```sh
claude mcp add -s user keepassxc -- kpx-mcp
```

接著就可以問：*「我有哪些 GitHub 帳號？」*

<details>
<summary><b>Claude Desktop、Cursor 與其他 MCP 工具</b></summary>

把下面的內容加進該工具的 MCP 設定。如果它找不到 `kpx-mcp`，改用 `which kpx-mcp`（Windows 用 `where kpx-mcp`）查到的完整路徑。

```json
{
  "mcpServers": {
    "keepassxc": {
      "command": "kpx-mcp"
    }
  }
}
```

</details>

<details>
<summary><b>金鑰檔、新密碼庫與 Windows</b></summary>

- **金鑰檔**：`kpx config ~/Passwords.kdbx --keyfile ~/passwords.key`。若密碼庫只用金鑰檔解鎖，不必執行 `kpx login`。
- **新密碼庫**：用 `kpx init ~/Passwords.kdbx --password` 取代 `kpx config` 與 `kpx login`。
- **Windows**：在 PowerShell 執行相同的指令。
- **環境變數**：`KPX_DB` 與 `KPX_KEYFILE` 優先於儲存的設定，見 [Settings](docs/guides/commands.md#settings)。

</details>

## 權限

在 MCP 伺服器的環境變數中設定：

| 設定 | AI 可以 |
|---|---|
| *不設定* | 查詢條目：標題、帳號、網址、備註與 tag |
| `KPX_MCP_REVEAL=1` | 另可讀取密碼與 TOTP |
| `KPX_MCP_WRITE=1` | 另可新增、修改、刪除條目 |
| `KPX_MCP_FILES=1` 加上 `KPX_MCP_FILE_DIRS=/path/to/project` | 另可使用檔案，只限這些資料夾：套用範本、匯入、匯出 |
| `KPX_MCP_GROUPS=Work,Lab` | 以上操作只限這些群組 |

每次呼叫都會重新解鎖密碼庫。若覺得太慢，可讓伺服器[短暫保持解鎖](docs/SECURITY.md#keeping-the-database-unlocked)。

> [!IMPORTANT]
> AI 若能執行 shell 指令，這些設定就限制不了它：它可以自己執行 `kpx secret`。連接之前請先讀 [Security](docs/SECURITY.md)。

## 指令

```sh
kpx search github                                                       # 查詢條目
kpx run --env TOKEN='kp://{Web/GitHub}#API_TOKEN' -- ./deploy.sh        # 使用密碼
kpx render app.env.tpl app.env --format shell                           # 套用範本
kpx host web-1                                                          # 查主機的登入帳號
kpx lint                                                                # 檢查失效參照、重複與過期的密碼
```

`kp://{群組/標題}#欄位` 指向一個值，所以腳本與範本可以分享，不會帶出密碼。詳見 [Commands and settings](docs/guides/commands.md)。從 1.1 更新請照 [Upgrading](docs/guides/upgrading.md) 的步驟進行。

## 支援平台

| | macOS | Linux | Windows |
|---|:---:|:---:|:---:|
| MCP 伺服器與指令 | ✅ | ✅ | ✅ |
| `kpx ssh-add`、`kpx run --askpass` | ✅ | ✅ | — |

需要 Python 3.12 以上。寫入功能需要 KDBX 4 格式的密碼庫。

## 文件

[安全說明](docs/SECURITY.md) · [指令與設定](docs/guides/commands.md) · [疑難排解](docs/guides/troubleshooting.md) · [批次匯入](docs/guides/bulk-import.md) · [更新紀錄](docs/CHANGELOG.md) · [全部文件](docs/README.md)（皆為英文）

參與開發請先讀[貢獻指南](docs/CONTRIBUTING.md)（英文）。

## 授權

[GPL-3.0](LICENSE)。本專案為獨立開發，與 KeePassXC 官方無關。
