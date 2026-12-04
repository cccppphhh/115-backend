import json
import os

import requests

API_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
MODEL = "minimaxai/minimax-m3.1-flash"
MAX_STEPS = 5
TASK = (
    "先用 http_get 抓取 https://example.com。收到結果後，"
    "下一輪再用 http_get 抓取 https://example.org。"
    "兩次工具呼叫請分在不同輪，最後用中文比較兩個頁面的狀態碼與內容摘要。"
)
HTTP_GET_TOOL = {
    "type": "function",
    "function": {
        "name": "http_get",
        "description": "Fetch a URL with HTTP GET and return its status and a short body summary.",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Absolute HTTP(S) URL."},
            },
            "required": ["url"],
        },
    },
}


def call_model(messages, api_key):
    response = requests.post(
        API_URL,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": MODEL,
            "messages": messages,
            "tools": [HTTP_GET_TOOL],
            "max_tokens": 512,
            "temperature": 1,
            "top_p": 0.95,
        },
        timeout=60,
    )
    print(f"model_status={response.status_code}")
    response.raise_for_status()
    return response.json()["choices"][0]["message"]


def dispatch(name, arguments):
    if name != "http_get":
        raise ValueError(f"unknown tool: {name}")
    url = json.loads(arguments)["url"]
    response = requests.get(url, timeout=10)
    return {"status_code": response.status_code, "body_summary": response.text[:120]}


def run_agent(task, api_key, max_steps=MAX_STEPS):
    messages = [{"role": "user", "content": task}]
    print(f"task={task}")
    for step in range(1, max_steps + 1):
        before = len(messages)
        message = call_model(messages, api_key)
        tool_calls = message.get("tool_calls") or []
        messages.append(message)

        if not tool_calls:
            print(f"step={step} type=final messages={before}->{len(messages)}")
            print(f"reply={message.get('content') or ''}")
            print("stop=no_tool_calls")
            return 0

        print(f"step={step} type=tool_call calls={len(tool_calls)} messages_sent={before}")
        for call in tool_calls:
            function = call["function"]
            result = dispatch(function["name"], function["arguments"])
            content = json.dumps(result, ensure_ascii=False)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": content})
            print(f"  {call['id']} {function['name']} {function['arguments']} -> {content}")
        roles = " -> ".join(item["role"] for item in messages)
        print(f"messages={before}->{len(messages)} roles={roles}")

    print(f"stop=max_steps max_steps={max_steps}")
    return 1


def main():
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        raise SystemExit("請先設定 NVIDIA_API_KEY 環境變數。")
    try:
        return run_agent(TASK, api_key)
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
        print(f"stop=error error_type={type(exc).__name__}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
