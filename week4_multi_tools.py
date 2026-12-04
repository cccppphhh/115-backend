import argparse
import json
import os
from pathlib import Path
from time import sleep
from urllib.parse import urlsplit

import requests

API_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
MODEL = "minimaxai/minimax-m3.1-flash"
MAX_STEPS = 5
WORKSPACE = Path(__file__).resolve().parent
TASKS = {
    "success": (
        "請用 http_get 抓取 https://example.com，並用 read_file 讀取 sample.txt。"
        "收到兩個工具結果後，用中文摘要 HTTP 狀態碼和檔案內容。"
    ),
    "failure": (
        "請用 read_file 讀取 missing_week4_demo.txt。若讀取失敗，"
        "請根據工具結果用中文回報錯誤代碼和原因，然後結束。"
    ),
}


def success(data):
    return {"ok": True, "data": data, "error": None}


def failure(code, message, **details):
    return {"ok": False, "data": None, "error": {"code": code, "message": message, **details}}


def http_get(url):
    address = urlsplit(url)
    if address.scheme not in {"http", "https"} or not address.hostname:
        raise ValueError("url 必須是完整的 HTTP 或 HTTPS 網址。")
    response = requests.get(url, timeout=10)
    if not 200 <= response.status_code < 300:
        return failure("http_status", "HTTP 回應超出 2xx 範圍。", status_code=response.status_code)
    return success({"status_code": response.status_code, "body_summary": response.text[:120]})


def read_file(path):
    target = (WORKSPACE / path).resolve()
    if not target.is_relative_to(WORKSPACE):
        raise ValueError("path 必須指向 Week 4 資料夾內的檔案。")
    with target.open(encoding="utf-8") as stream:
        return success({"path": target.relative_to(WORKSPACE).as_posix(), "text": stream.read(500)})


TOOLS = {
    "http_get": (http_get, "Fetch an HTTP(S) URL and return its status and body summary.", "url"),
    "read_file": (read_file, "Read a UTF-8 text file relative to the Week 4 folder.", "path"),
}


def tool_schemas():
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": {
                    "type": "object",
                    "properties": {parameter: {"type": "string"}},
                    "required": [parameter],
                    "additionalProperties": False,
                },
            },
        }
        for name, (_, description, parameter) in TOOLS.items()
    ]


def dispatch(name, arguments):
    if name not in TOOLS:
        return failure("unknown_tool", "工具未註冊。")
    handler, _, parameter = TOOLS[name]
    try:
        args = json.loads(arguments)
    except (json.JSONDecodeError, TypeError):
        return failure("invalid_json", "工具參數必須是合法的 JSON。")
    if not isinstance(args, dict) or args.keys() != {parameter}:
        return failure("invalid_arguments", f"工具參數必須只包含 {parameter}。")
    value = args[parameter]
    if not isinstance(value, str) or not value.strip():
        return failure("invalid_arguments", f"{parameter} 必須是非空的字串。")

    try:
        return handler(value)
    except requests.Timeout:
        return failure("timeout", "HTTP 請求逾時。")
    except requests.ConnectionError:
        return failure("connection_error", "無法連線到目標網址。")
    except requests.RequestException:
        return failure("request_error", "HTTP 請求失敗。")
    except FileNotFoundError:
        return failure("file_not_found", "找不到指定的檔案。")
    except UnicodeError:
        return failure("invalid_encoding", "無法以 UTF-8 讀取檔案。")
    except (OSError, RuntimeError):
        return failure("file_error", "無法讀取或解析指定的檔案路徑。")
    except ValueError as exc:
        return failure("invalid_arguments", str(exc))


def call_model(messages, api_key):
    payload = {
        "model": MODEL,
        "messages": messages,
        "tools": tool_schemas(),
        "max_tokens": 512,
        "temperature": 1,
        "top_p": 0.95,
    }
    for retry_delay in (2, 4, 0):
        response = requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=60,
        )
        print(f"model_status={response.status_code}", flush=True)
        if response.status_code != 503 or retry_delay == 0:
            break
        print(f"model_retry status=503 wait_seconds={retry_delay}", flush=True)
        sleep(retry_delay)
    response.raise_for_status()
    return response.json()["choices"][0]["message"]


def run_agent(task, api_key, max_steps=MAX_STEPS):
    messages = [{"role": "user", "content": task}]
    print(f"task={task}", flush=True)
    for step in range(1, max_steps + 1):
        before = len(messages)
        print(f"step={step} model_request messages_sent={before}", flush=True)
        message = call_model(messages, api_key)
        tool_calls = message.get("tool_calls") or []
        messages.append(message)

        if not tool_calls:
            print(f"step={step} type=final messages={before}->{len(messages)}", flush=True)
            print(f"reply={message.get('content') or ''}", flush=True)
            print("stop=no_tool_calls", flush=True)
            return 0

        print(f"step={step} type=tool_call calls={len(tool_calls)}", flush=True)
        for call in tool_calls:
            function = call["function"]
            name = function["name"]
            result = dispatch(name, function.get("arguments"))
            tool_message = {
                "role": "tool",
                "tool_call_id": call["id"],
                "content": json.dumps(result, ensure_ascii=False),
            }
            messages.append(tool_message)
            print(f"tool={name} tool_result={json.dumps(tool_message, ensure_ascii=False)}", flush=True)
        print(f"messages={before}->{len(messages)}", flush=True)

    print(f"stop=max_steps max_steps={max_steps}", flush=True)
    return 1


def main():
    parser = argparse.ArgumentParser(description="Week 4 多工具與錯誤回填")
    parser.add_argument("scenario", choices=TASKS, help="選擇成功或失敗案例")
    args = parser.parse_args()
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        raise SystemExit("請先設定 NVIDIA_API_KEY 環境變數。")
    try:
        return run_agent(TASKS[args.scenario], api_key)
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
        print(f"stop=error error_type={type(exc).__name__}", flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
