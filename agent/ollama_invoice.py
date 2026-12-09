import json
import os
from typing import Any

import requests
from fastapi import HTTPException

from agent.data_api_tools import MAX_ID, TOOL_DEFINITIONS


INVOICE_TOOLS = [tool for tool in TOOL_DEFINITIONS if tool["function"]["name"] == "get_invoice"]


def chat(messages: list[dict[str, Any]], *, planning: bool) -> dict[str, Any]:
    base_url = os.environ.get("EADP_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    payload = {
        "model": os.environ.get("EADP_OLLAMA_MODEL", "qwen3:4b-instruct"),
        "messages": messages,
        "options": {"temperature": 0, "num_predict": 256},
        "stream": False,
    }
    if planning:
        payload["tools"] = INVOICE_TOOLS

    try:
        response = requests.post(
            f"{base_url}/api/chat",
            json=payload,
            timeout=(3, 90),
            allow_redirects=False,
        )
        response.raise_for_status()
        message = response.json()["message"] if response.status_code == 200 else None
    except (requests.RequestException, ValueError, KeyError, TypeError):
        raise HTTPException(502, "Ollama did not return a usable response") from None
    if not isinstance(message, dict):
        raise HTTPException(502, "Ollama did not return a usable response")
    return message


def plan_invoice_lookup(messages: list[dict[str, Any]]) -> int:
    calls = chat(messages, planning=True).get("tool_calls", [])
    if calls == []:
        raise HTTPException(422, "Ask for the status of an invoice and include its numeric ID")
    if not isinstance(calls, list) or len(calls) != 1:
        raise HTTPException(502, "Ollama returned an invalid invoice lookup")
    try:
        function = calls[0]["function"]
        arguments = function["arguments"]
        invoice_id = arguments["invoice_id"]
        if (
            function["name"] != "get_invoice"
            or set(arguments) != {"invoice_id"}
            or type(invoice_id) is not int
            or not 1 <= invoice_id <= MAX_ID
        ):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise HTTPException(502, "Ollama returned an invalid invoice lookup") from None
    return invoice_id


def answer_with_invoice(messages: list[dict[str, Any]], evidence: dict[str, Any]) -> str:
    messages = [
        *messages,
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"function": {"name": "get_invoice", "arguments": {"invoice_id": evidence["id"]}}}],
        },
        {"role": "tool", "tool_name": "get_invoice", "content": json.dumps(evidence)},
    ]
    final = chat(messages, planning=False)
    content = final.get("content")
    if final.get("tool_calls") or not isinstance(content, str) or not content.strip():
        raise HTTPException(502, "Ollama did not return a final invoice answer")
    return content.strip()
