# 技術棧

| 技術 | 版本 | 用途 |
|---|---|---|
| Python | >=3.12 | 執行環境 |
| uv、uv_build | 建置後端 0.13 系列 | 套件管理與建置 |
| mcp | >=2.4.1 | MCP 伺服器（stdio） |
| pykeepass | >=4.2 | 讀寫 KDBX 4 |
| pyotp | >=2.12 | TOTP |
| pytest、pytest-xdist | 開發用 | 測試與平行執行 |
| ruff | 開發用 | Lint，`UP` 規則檢查過時寫法 |

實際版本以 `uv.lock` 為準。

## 規則
- 新增套件前，確認標準函式庫或現有套件無法滿足
- 新增套件時，同一次 commit 更新本表
- 主版本升級先詢問
- 升級 pykeepass 後，必須通過與 `keepassxc-cli` 的互通測試
- 禁止使用 deprecated 或停止維護的套件
