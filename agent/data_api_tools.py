import os
from typing import Any

import requests


API_BASE_URL = os.getenv("EADP_DATA_API_URL", "http://127.0.0.1:18080").rstrip("/")
MAX_ID = 2**63 - 1


def _get(path: str, *, params: dict[str, int] | None = None, token: str | None = None) -> Any:
    headers = {"Authorization": f"Bearer {token}"} if token is not None else None
    response = requests.get(f"{API_BASE_URL}{path}", params=params, headers=headers, timeout=5, allow_redirects=False)
    response.raise_for_status()
    if response.status_code != 200:
        raise requests.HTTPError("Unexpected data API response", response=response)
    return response.json()


def list_companies() -> list[dict[str, Any]]:
    return _get("/companies")


def get_company(company_id: int) -> dict[str, Any]:
    return _get(f"/companies/{company_id}")


def list_invoices(company_id: int, *, token: str | None = None) -> list[dict[str, Any]]:
    return _get("/invoices", params={"company_id": company_id}, token=token)


def get_invoice(invoice_id: int, *, token: str | None = None) -> dict[str, Any]:
    return _get(f"/invoices/{invoice_id}", token=token)


_TOOLS = {
    "list_companies": (list_companies, "List companies and their IDs.", None),
    "get_company": (get_company, "Get a company by its ID.", "company_id"),
    "list_invoices": (list_invoices, "List invoices for a company.", "company_id"),
    "get_invoice": (get_invoice, "Get an invoice by its ID.", "invoice_id"),
}

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {argument: {"type": "integer", "minimum": 1, "maximum": MAX_ID}} if argument else {},
                "required": [argument] if argument else [],
                "additionalProperties": False,
            },
        },
    }
    for name, (_, description, argument) in _TOOLS.items()
]


def execute_tool(name: str, arguments: object) -> dict[str, Any] | list[dict[str, Any]]:
    if name not in _TOOLS:
        raise ValueError(f"Unknown tool: {name}")

    handler, _, argument = _TOOLS[name]
    expected = {argument} if argument else set()
    if not isinstance(arguments, dict) or set(arguments) != expected:
        raise ValueError(f"Invalid arguments for {name}")

    if argument:
        value = arguments[argument]
        if type(value) is not int or not 1 <= value <= MAX_ID:
            raise ValueError(f"{argument} must be a positive integer ID")

    return handler(**arguments)
