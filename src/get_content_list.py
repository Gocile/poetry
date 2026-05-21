"""
get_content_list.py

Reads resources/name_list.md, skipping headings and blank lines and numeric prefixes,
batches every N (default 5) items into a user_prompt, leaves a sys_prompt placeholder
for manual editing, sends the payload to an Alibaba Bairui API endpoint (configurable),
receives responses and appends them to resources/content_list.json without overwriting.

Usage examples (PowerShell):
  $env:BAIRUI_ENDPOINT = 'https://your-bairui-endpoint.example.com/api'
  $env:BAIRUI_API_KEY = 'your_api_key_here'
  python src/get_content_list.py --dry-run
  python src/get_content_list.py --endpoint "https://..." --api-key "..."

Note: The actual request/authorization headers may need adjustment to match the
Alibaba Bairui API spec. Replace the placeholder header logic below with the
correct authentication method (e.g., HMAC, Bearer token, etc.).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Dict, Any

try:
    import requests
except Exception:
    requests = None  # will check later


BASE_DIR = Path(__file__).resolve().parents[1]
RESOURCES_DIR = BASE_DIR / "resource"
NAME_LIST = RESOURCES_DIR / "name_list.md"
CONTENT_JSON = RESOURCES_DIR / "content_list.json"

NUM_PREFIX_RE = re.compile(r"^\s*\d+\.\s*")
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+")


def parse_name_list(path: Path) -> List[str]:
    """Read the markdown and return cleaned item lines.

    Rules:
    - Skip lines that are headings (start with #), horizontal rules (---), or blank
    - Remove leading numeric prefixes like '1. '
    - Strip surrounding whitespace
    """
    items: List[str] = []
    with path.open("r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            # skip markdown headings and horizontal rules
            if HEADING_RE.match(line) or line.startswith("---"):
                continue
            # Remove list numeric prefix like '1. '
            cleaned = NUM_PREFIX_RE.sub("", line)
            # Remove (ok) markings
            cleaned = cleaned.replace("(ok)", "").replace("（ok）", "").strip()
            # Some lines might still start with other punctuation, strip again
            cleaned = cleaned.strip()
            if cleaned:
                items.append(cleaned)
    return items


def batch_items(items: List[str], size: int) -> Iterable[List[str]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


def build_payload(sys_prompt: str, user_prompt: str) -> Dict[str, Any]:
    # Structure may need to be adapted to the real Bairui API
    return {
        # Use qwen-max model as requested
        "model": "qwen-max",
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt}
        ]
    }


def extract_json_from_response(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract and parse the JSON array of poems returned by the model."""
    try:
        content = data.get("choices", [])[0].get("message", {}).get("content", "")
        # Remove markdown JSON code blocks if present
        content = re.sub(r'```json\s*(.*?)\s*```', r'\1', content, flags=re.DOTALL)
        content = content.strip()
        parsed = json.loads(content)
        if isinstance(parsed, list):
            return parsed
        elif isinstance(parsed, dict):
            return [parsed]
    except Exception as e:
        print(f"  [Parse Error] Failed to parse model output: {e}")
    return []


def send_to_bairui(
    endpoint: str, api_key: str, payload: Dict[str, Any], timeout: int = 30
) -> Dict[str, Any]:
    """Send payload to the configured endpoint and return parsed JSON response.

    NOTE: Adjust headers/auth method to match the real API.
    """
    if requests is None:
        raise RuntimeError("The 'requests' library is required. Install with: pip install requests")

    headers = {
        "Content-Type": "application/json",
    }
    # Common patterns: Bearer token or x-api-key. Update as needed.
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        # headers["x-api-key"] = api_key

    resp = requests.post(endpoint, json=payload, headers=headers, timeout=timeout)
    try:
        data = resp.json()
    except ValueError:
        # Non-JSON response
        data = {"raw_text": resp.text}
    return {"status_code": resp.status_code, "data": data}


def load_existing_results(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    try:
        return json.loads(text)
    except Exception:
        # If file is corrupted or not a list, back it up and start fresh
        backup = path.with_suffix(".backup-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S") + ".json")
        path.replace(backup)
        print(f"Warning: {path} was not valid JSON and was backed up to {backup}")
        return []


def append_results_atomic(path: Path, new_entries: List[Dict[str, Any]]) -> None:
    existing = load_existing_results(path)
    combined = existing + new_entries
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(combined, ensure_ascii=False, indent=2), encoding="utf-8")
    # atomic replace
    tmp.replace(path)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read name_list.md, batch items, call Bairui API, and append results.")
    parser.add_argument("--endpoint", help="Bairui API endpoint URL. Can also set BAIRUI_ENDPOINT env var.")
    parser.add_argument("--api-key", help="API key/token for Bairui. Can also set BAIRUI_API_KEY env var.")
    parser.add_argument("--batch-size", type=int, default=5, help="Number of items per request batch (default: 5)")
    parser.add_argument("--timeout", type=int, default=120, help="HTTP request timeout seconds")
    parser.add_argument("--dry-run", action="store_true", help="Do everything except actually send HTTP requests; write simulated responses")
    parser.add_argument("--sys-prompt-file", help="Optional path to a file containing the system prompt. If omitted a placeholder is used.")
    args = parser.parse_args(argv)

    endpoint = "https://example.com/v1/chat/completions"
    api_key = "sk-example_numbers"

    if not endpoint and not args.dry_run:
        print("Error: No endpoint provided and not running in --dry-run. Set --endpoint or BAIRUI_ENDPOINT.")
        return 2

    if not api_key and not args.dry_run:
        print("Warning: No API key provided. Requests may fail if the API requires authentication.")

    if args.sys_prompt_file:
        sys_prompt = Path(args.sys_prompt_file).read_text(encoding="utf-8")
    else:
        # Use the system prompt provided by the user (Chinese)
        sys_prompt = (
            "角色：你是一个精通古诗词的数据清洗专家。\n"
            "任务：请根据提供的诗词目录，输出其完整的正文和作者，只能出现原文，禁止写一半然后用省略号代替。\n"
            "限制条件：\n\n"
            "严格按照以下 JSON 数组格式输出，不要包含任何 Markdown 块标记（如 ```json ）或者无关内容。\n\n"
            "content 字段必须是完整原文的字符串，禁止用空格代替标点。\n\n"
            "格式示例：\n"
            "[\n"
            "{\n"
            "\"title\": \"赠汪伦\",\n"
            "\"author\": \"李白\",\n"
            "\"content\": \"李白乘舟将欲行，忽闻岸上踏歌声。桃花潭水深千尺，不及汪伦送我情。\"\n"
            "}\n"
            "]\n\n"
            "请基于我给出的目录开始生成："
        )

    existing_items = load_existing_results(CONTENT_JSON)
    existing_titles = set(
        item.get("title") for item in existing_items if isinstance(item, dict) and item.get("title")
    )

    items = parse_name_list(NAME_LIST)
    if not items:
        print(f"No items found in {NAME_LIST}")
        return 0

    items_to_process = []
    for item in items:
        match = re.search(r'《(.*?)》', item)
        if match:
            title = match.group(1)
            # Sometimes titles have parts after it, just check the core part or full match
            # But the extracted json has exact title. Let's do a substring check just in case.
            # E.g. extracted title: "静夜思"
            if title in existing_titles:
                continue
        items_to_process.append(item)
    
    items = items_to_process

    print(f"Found {len(items)} remaining items to process from {NAME_LIST}; batching {args.batch_size} per request.")

    if not items:
        print("All items have already been processed.")
        return 0

    for idx, batch in enumerate(batch_items(items, size=args.batch_size), start=1):
        user_prompt = "\n".join(batch)
        payload = build_payload(sys_prompt=sys_prompt, user_prompt=user_prompt)
        print(f"Processing batch #{idx}: {len(batch)} items")

        if args.dry_run:
            # Simulate a response
            simulated_poem = {
                "title": "模拟标题",
                "author": "模拟作者",
                "content": f"[dry-run] 模拟诗句批次: {idx}"
            }
            # Append immediately to simulate saving progress
            RESOURCES_DIR.mkdir(parents=True, exist_ok=True)
            append_results_atomic(CONTENT_JSON, [simulated_poem])
            # small sleep to mimic rate
            time.sleep(0.05)
            continue

        try:
            print("发送请求...")
            resp = send_to_bairui(endpoint=endpoint, api_key=api_key, payload=payload, timeout=args.timeout)
        except Exception as e:
            print(f"Error sending batch #{idx}: {e}")
            continue

        if resp.get("status_code") == 200:
            extracted = extract_json_from_response(resp.get("data", {}))
            if extracted:
                RESOURCES_DIR.mkdir(parents=True, exist_ok=True)
                append_results_atomic(CONTENT_JSON, extracted)
                print(f"Appended {len(extracted)} entries to {CONTENT_JSON}")
            else:
                print(f"Warning: Could not extract valid payload from batch #{idx}")
                print(f"Raw data: {resp.get('data')}")
        else:
            print(f"Error: API returned HTTP {resp.get('status_code')} for batch #{idx}")
            print(f"Raw response: {resp.get('data')}")

        # avoid hammering API
        time.sleep(0.1)

    print("Finished processing all batches.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

