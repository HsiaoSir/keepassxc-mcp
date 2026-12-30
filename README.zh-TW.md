<div align="center">

# keepassxc-mcp

**讓 AI 使用你的 KeePassXC 密碼庫，而不必交出密碼**

[![check](https://github.com/HsiaoSir/keepassxc-mcp/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/HsiaoSir/keepassxc-mcp/actions/workflows/check.yml) [![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776ab)](pyproject.toml) [![Platforms](https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-555)](#支援平台) [![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-3fb950)](LICENSE)

[English](README.md) · **繁體中文**

<img src="docs/assets/overview.zh-TW.svg" alt="AI 可以查詢條目但看不到密碼；kpx run 解鎖你的 .kdbx 檔，把密碼只放進單一指令的環境變數。" width="860">

</div>

> [!NOTE]
> 多個 MCP client、平行工具呼叫與 CLI 可以寫入同一個密碼庫：它們會輪流寫入；若 KeePassXC 在這段期間存過檔，寫入會被拒絕。每次寫入前都會保留上一版，見 [Restore an earlier version](docs/guides/troubleshooting.md#restore-an-earlier-version)。1.1.0 以前的版本沒有這項保護。仍請自行備份，並先了解[限制](docs/SECURITY.md#writing-safely)。

## 特色

- **預設安全**：AI 可以查詢，但在你開放之前，看不到密碼也不能修改
- **只在本機**：直接讀取 `.kdbx` 檔，不連網，也不需要開著 KeePassXC
- **密碼只到需要的地方**：`kpx run` 把密碼放進單一指令的環境變數，不進對話或日誌
- **主密碼有妥善保管**：存放在 macOS、Windows 或 Linux 的系統鑰匙圈
- **謹慎對待資料**：寫入前保留上一版；KeePassXC 剛存過的變更不會被蓋掉

## 快速開始

**1. 安裝**，使用 [uv](https://docs.astral.sh/uv/)：

```sh
uv tool install git+https://github.com/HsiaoSir/keepassxc-mcp
```

**2. 連接密碼庫。** 主密碼只需輸入一次，會存進系統鑰匙圈：

```sh
export KPX_DB="$HOME/Passwords.kdbx"
kpx login
kpx doctor
```

**3. 連接 AI。** 以 Claude Code 為例：

```sh
claude mcp add -s user keepassxc -e KPX_DB="$KPX_DB" -- kpx-mcp
```

接著就可以問：*「我有哪些 GitHub 帳號？」*

<details>
<summary><b>Claude Desktop、Cursor 與其他 MCP 工具</b></summary>

把下面的內容加進該工具的 MCP 設定。如果它找不到 `kpx-mcp`，改用 `which kpx-mcp`（Windows 用 `where kpx-mcp`）查到的完整路徑。

```json
{
  "mcpServers": {
    "keepassxc": {
      "command": "kpx-mcp",
      "env": { "KPX_DB": "/path/to/Passwords.kdbx" }
    }
  }
}
```

</details>

<details>
<summary><b>Windows、金鑰檔與新密碼庫</b></summary>

- **Windows PowerShell**：把 `export` 那行改成 `$env:KPX_DB = "$HOME\Passwords.kdbx"`，第 3 步也改用 `$env:KPX_DB`。
- **金鑰檔**：在終端機與 MCP 設定中，除了 `KPX_DB` 再加上 `KPX_KEYFILE`。
- **新密碼庫**：把 `kpx login` 換成 `kpx init --password`。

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

`kp://{群組/標題}#欄位` 指向一個值，所以腳本與範本可以分享，不會帶出密碼。詳見 [Commands and settings](docs/guides/commands.md)。從 1.1 更新請先看 [Upgrading](docs/guides/upgrading.md)。

## 支援平台

| | macOS | Linux | Windows |
|---|:---:|:---:|:---:|
| MCP 伺服器與指令 | ✅ | ✅ | ✅ |
| `kpx ssh-add`、`kpx run --askpass` | ✅ | ✅ | — |

需要 Python 3.12 以上。寫入功能需要 KDBX 4 格式的密碼庫。

## 文件

[安全說明](docs/SECURITY.md) · [指令與設定](docs/guides/commands.md) · [疑難排解](docs/guides/troubleshooting.md) · [批次匯入](docs/guides/bulk-import.md) · [全部文件](docs/README.md)（皆為英文）

參與開發請執行 `make check`，並先讀[目錄結構](docs/development/structure.md)與[開發總則](AGENTS.md)。

## 授權

[GPL-3.0](LICENSE)。本專案為獨立開發，與 KeePassXC 官方無關。
