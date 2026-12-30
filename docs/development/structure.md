# 目錄結構

```
src/kpx_mcp/
  cli.py                    kpx 指令，只做參數解析與輸出
  mcp_server.py             MCP 工具，只做轉接
  lookup/                   讀取、搜尋、主機查詢、lint、doctor
  editing/                  新增、修改、刪除、附件
  importing/                依定位規格批次匯入
  locating/                 檢查檔案內容是否已入庫
  injection/                把值交給檔案、指令與 ssh-agent
  storage/                  vault 的開啟、儲存、備份，以及私密檔寫入
  integrations/ssh_agent/   ssh-add 與 KeeAgent 設定
  entries/                  參照、欄位、TOTP、密碼產生，只處理已開啟的條目
  config.py errors.py log.py
tests/
  unit/                     不開 vault
  integration/              使用臨時 vault，不碰 ~/Vaults
docs/
  README.md                 文件目錄
  guides/                   查詢流程、指令、vault 結構、匯入、除錯
  development/              目錄規則、技術棧
  issues/                   未解問題、教訓
  decisions.md              設計原因
.claude/skills/             給 agent 的用法
```

## 依賴方向

進入點 → 功能（`lookup`、`editing`、`importing`、`locating`、`injection`）→ `storage`、`integrations` → `entries` → `config`、`errors`、`log`

- 功能之間只允許 `importing` 使用 `editing` 與 `lookup`
- 由 `tests/unit/test_dependencies.py` 檢查，新增模組時同步更新其中的 `ALLOWED`

## 規則
- 進入點不得直接操作 vault，`entries/` 不得開檔
- 新的外部系統放 `integrations/<系統名>/`
- 指令、工具名稱與參數必須向下相容
- Python 套件名用底線，其餘檔名與資料夾用小寫加連字號
- 單一資料夾超過約 15 個檔案或混合職責時拆分，沒有內容不建立
- 根目錄只放 README 系列、LICENSE、AI 指令檔與工具強制要求的檔案
- 新增或搬移資料夾時，同一次 commit 更新本檔
- vault、金鑰與備份不進本專案
