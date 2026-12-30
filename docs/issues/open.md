# 未解問題

## 高負載時 MCP 連線逾時
- 位置：`src/kpx_mcp/mcp_server.py` 啟動階段
- 現象：載入 `mcp` 套件耗時 15 到 25 秒，超過 Claude Code 的 30 秒連線上限
- 重現：load average 超過 100 時啟動 Claude Code
- 嚴重程度：低，可改用 `kpx` CLI

## KeeAgent 設定未跳脫附件名稱
- 位置：`src/kpx_mcp/integrations/ssh_agent/keeagent.py`
- 現象：附件名稱含 `&` 或 `<` 時會產生不合法的 XML
- 重現：匯入名為 `a&b` 的金鑰附件並設定 `ssh_agent`
- 嚴重程度：低

## 密碼庫不存在時自動建立
- 位置：`src/kpx_mcp/storage/vault.py` 的 `open_vault`
- 現象：`KPX_DB` 打錯字時建立一個空的新庫，不報錯
- 重現：`KPX_DB=/tmp/typo/x.kdbx kpx search a`
- 嚴重程度：中，改為報錯會改變既有行為，待決定
