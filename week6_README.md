# Week 6 CLI agent

## 執行

需要 Python 3、`requests` 和 `NVIDIA_API_KEY`。在專案根目錄的 PowerShell 執行，可沿用 Week 5 設定好的金鑰。

```powershell
python -u .\week6\week6_harness.py "請用 http_get 抓取 https://example.com，接著用 read_file 讀取 week6_sample.txt，最後用中文整理 HTTP 狀態碼與檔案內容。" --trace .\week6\week6_demo_live_trace.jsonl
```

`NVIDIA_MODEL` 預設為 `minimaxai/minimax-m3.1-flash`，`MAX_STEPS` 預設為 5 輪，`REQUEST_TIMEOUT` 預設為 60 秒。`--trace` 可指定 JSONL 檔案，預設附加到 Week 6 資料夾的 `trace.jsonl`。

## 架構與工具

CLI 把任務加入對話，模型回傳工具提案後，程式驗證參數、分派工具，並以相同的 `tool_call_id` 回填結果。下一輪請求帶著完整的對話狀態。模型沒有提出新工具呼叫時，CLI 顯示最終回覆並結束。達到步數上限、模型請求失敗或 trace 無法寫入時，程式以非零結束碼退出。HTTP 503 最多重試兩次。

| 工具 | 可執行的操作 |
| --- | --- |
| `http_get` | 抓取 `https://example.com` 並回傳狀態碼及前 120 個字元。禁止跟隨重新導向。 |
| `read_file` | 讀取與程式同層的 `week6_sample.txt` 最多 500 個字元。拒絕其他路徑和符號連結。 |

`--dry-run` 仍會呼叫模型取得提案。允許的提案會記錄為 `preview`，工具不會讀檔或發出 GET。越權提案會回填錯誤。這個 CLI 適用於課程指定的示範資料，模型可能提早結束，因此驗收以 trace 實際出現的工具事件為準。

## 驗收紀錄

按 `run_id` 找出整次執行，再用 `step` 和 `call` 配對同一輪的工具輸入、結果和狀態碼。最後的 `stop` 事件會指出停止原因。Trace 保存狀態和摘要欄位，省略金鑰、Authorization header、任務原文和原始結果正文。

隨附的 `demo_trace.jsonl` 由離線端到端測試產生。模型和 HTTP 伺服器的回覆由測試模擬，檔案實際讀取。上方指令會將 NVIDIA API 實跑紀錄附加到 `week6_demo_live_trace.jsonl`。改名前產生的紀錄保留當時的檔名 `sample.txt`。
