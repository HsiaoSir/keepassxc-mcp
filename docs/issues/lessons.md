# 教訓

- macOS 的 socket 路徑上限 104 字元：測試 ssh-agent 時 socket 放 `/tmp`，不放 pytest 的 `tmp_path`。
- askpass 腳本直接呼叫 `kpx secret` 會讓每次登入都重開 vault：多台主機一律用 `kpx run --askpass`。
