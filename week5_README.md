# Week 5 執行紀錄與邊界

在專案根目錄的 PowerShell 執行。可沿用 Week 4 已設定好金鑰的視窗。

```powershell
python -u .\week5\week5_traced_agent.py success --trace .\week5\week5_trace_live.jsonl
python -u .\week5\week5_traced_agent.py denied --trace .\week5\week5_trace_live.jsonl
python -u .\week5\week5_traced_agent.py success --dry-run --trace .\week5\week5_trace_live.jsonl
```

## 環境變數

| 變數 | 用途 | 預設值 |
| --- | --- | --- |
| `NVIDIA_API_KEY` | NVIDIA API 認證 | 必須設定 |
| `NVIDIA_MODEL` | 模型 ID | `minimaxai/minimax-m3.1-flash` |
| `MAX_STEPS` | 模型迴圈步數上限 | `5` |
| `REQUEST_TIMEOUT` | 模型與 HTTP 工具的請求逾時秒數 | `60` |

## 工具限制與 trace

- `read_file` 只允許讀取與程式同層的 `week5_sample.txt`，並拒絕符號連結。越權請求會回填 `path_denied`。
- `http_get` 只允許課程示範網址 `https://example.com`，且禁止跟隨重新導向。
- `--dry-run` 會呼叫 NVIDIA 模型取得工具提案。程式驗證提案後顯示預計執行的工具與目標，並以 `dry_run` 結果回填。工具本身不會發送 GET 或開啟檔案。
- JSONL 每行是一筆事件。用 `run_id` 區分執行，用 `step` 和 `call` 配對同輪工具的輸入與輸出。模型事件記錄請求方法、路徑、訊息角色與 HTTP 狀態碼。工具事件記錄允許的目標、結果摘要及拒絕原因。
- trace 不寫入 API key、Authorization header、原始請求／回應正文、檔案內容或被拒絕的原始參數。未指定 `--trace` 時，程式會附加到 Week 5 資料夾的 `week5_trace.jsonl`。
- 隨附的 `week5_trace.jsonl` 是離線測試範例。模型與 HTTP 回應由測試模擬，成功案例的範例檔由程式實際讀取。上面的指令會將實跑紀錄附加到 `week5_trace_live.jsonl`。改名前產生的紀錄保留當時的檔名 `sample.txt`。
