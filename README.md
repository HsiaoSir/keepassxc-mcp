# keepassxc-mcp

讓 AI agent 與腳本安全取用 KeePassXC 密碼庫：`kpx` CLI 加上本機 MCP 伺服器。值只在使用的當下取出，不進對話、argv、git 或日誌。

## 安裝

需要 [uv](https://docs.astral.sh/uv/) 與 Python 3.12 以上。

```sh
git clone https://github.com/HsiaoSir/keepassxc-mcp.git
cd keepassxc-mcp
uv tool install -e .
kpx init      # 建立新的密碼庫；已有密碼庫則改設 KPX_DB 與 KPX_KEYFILE
claude mcp add -s user keepassxc -- ~/.local/bin/kpx-mcp
```

設定方式見[環境變數](docs/guides/commands.md#環境變數)。

## 使用

```sh
kpx host <名稱|IP>
kpx search '<關鍵字>'
kpx run --askpass 'kp://{Shared/帳密}' -- ./loop.sh
kpx locate <資料夾> -r --problems
```

## 檢查

```sh
kpx doctor    # 使用環境
make check    # 程式碼
```

## 文件

全部列在 [docs/](docs/README.md)。開發前先讀[開發總則](AGENTS.md)。
