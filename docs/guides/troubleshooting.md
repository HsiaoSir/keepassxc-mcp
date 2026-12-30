# 除錯

1. `kpx doctor`：檢查設定、檔案權限、密碼庫、備份、日誌與 ssh-agent，不顯示祕密，也不會建立密碼庫。`ok` 為 `false` 時看各項的 `detail`。
2. 錯誤回應都有 `request_id`，用它查日誌：

   ```sh
   grep <request_id> ~/.local/state/kpx/operations.log*
   ```

3. 需要更多細節時設 `KPX_LOG_LEVEL=DEBUG` 重做一次，會多記設定載入結果、開庫與 `ssh-add` 的耗時。

開發時以 `make check` 跑 Lint、單元與整合測試，全部使用臨時密碼庫。
