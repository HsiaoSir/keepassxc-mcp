# 批次匯入

`kpx import spec.json [--dry-run]`，MCP 為 `kp_import_spec`。

規格只寫每個值在現有檔案的哪裡，不寫值，所以規格本身沒有祕密。

```json
{
  "base": "/dir",
  "file": "default.md",
  "entries": [
    {
      "path": "Group/Title",
      "username": "admin",
      "password": {"line": 12, "code": 1, "contains": "admin"},
      "attributes": {"API_KEY": {"file": ".env", "env": "API_KEY"}},
      "protected": ["API_KEY"],
      "attachments": [{"file": "keys/id_ed25519"}],
      "expires": "2027-01-31",
      "tags": ["ai-ok"]
    }
  ]
}
```

## 定位方式

純字串是非祕密的常值，物件則指向值的位置：

| 定位 | 取得 |
|---|---|
| `{"line": N, "code": k}` | 第 N 行第 k 個 code span |
| `{"line": N, "cell": k}` | 第 N 行第 k 個表格欄位，去掉反引號與 `**` |
| `{"line": N, "after": "x", "until": "y"}` | 第 N 行兩個錨點之間的文字 |
| `{"line": N, "regex": "(..)"}` | 第 N 行 regex 的第一個群組 |
| `{"lines": [a, b]}` | 第 a 到 b 行原文 |
| `{"whole": true}` | 整個檔 |
| `{"env": "KEY"}` | dotenv 的值 |
| `{"json": "a.b"}` | JSON 路徑的值 |
| `{"literal": "x"}` | 常值 |

行號與 k 都從 1 起算。每個物件可再加：

- `"file"`：相對於 `base` 的檔案
- `"strip": true`：去掉頭尾空白
- `"contains"`：該行必須含有的非祕密錨點，行號漂移時會中止

## 條目的其他欄位

- `{"ref": "Shared/..."}`：帳號或密碼改存成參照
- 附件：`{"file": ..}` 或 `{"name": .., "content": <定位>}`
- `"ssh_agent": {"attachment", "lifetime", "add_at_open", "confirm"}`

## 保證

- 所有值都解析成功才開始寫入，寫入前先備份 vault
- 可重複執行，結果為 create、update 或 unchanged
