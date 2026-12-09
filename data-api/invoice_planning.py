import os

import requests
from fastapi import HTTPException

from agent.data_api_tools import MAX_ID, TOOL_DEFINITIONS


INVOICE_TOOLS = [tool for tool in TOOL_DEFINITIONS if tool["function"]["name"] == "get_invoice"]


def plan_invoice_lookup(question: str) -> int:
    base_url = os.environ.get("EADP_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    try:
        response = requests.post(
            f"{base_url}/api/chat",
            json={
                "model": os.environ.get("EADP_OLLAMA_MODEL", "qwen3:4b-instruct"),
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "For an invoice status question with a numeric invoice ID, call get_invoice once "
                            "with that ID. A number in an invoice reference such as ACME-903 is its invoice ID. "
                            "For other requests, ask for a numeric invoice ID without calling a tool."
                        ),
                    },
                    {"role": "user", "content": question},
                ],
                "tools": INVOICE_TOOLS,
                "options": {"temperature": 0, "num_predict": 256},
                "stream": False,
            },
            timeout=(3, 90),
            allow_redirects=False,
        )
        response.raise_for_status()
        calls = response.json()["message"].get("tool_calls", []) if response.status_code == 200 else None
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(502, "Ollama did not return a usable plan") from None

    if calls == []:
        raise HTTPException(422, "Ask for the status of an invoice and include its numeric ID")
    try:
        function = calls[0]["function"]
        arguments = function["arguments"]
        invoice_id = arguments["invoice_id"]
        if (
            not isinstance(calls, list)
            or len(calls) != 1
            or function["name"] != "get_invoice"
            or set(arguments) != {"invoice_id"}
            or type(invoice_id) is not int
            or not 1 <= invoice_id <= MAX_ID
        ):
            raise ValueError
    except (IndexError, ValueError, KeyError, TypeError):
        raise HTTPException(502, "Ollama returned an invalid invoice lookup") from None
    return invoice_id
