from typing import Annotated, Literal

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError

from agent.data_api_tools import get_invoice
from agent.ollama_invoice import answer_with_invoice, plan_invoice_lookup
from pilot_auth import PilotCaller


app = FastAPI(title="EADP Pilot Agent")


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    label: Literal["invoice_status_lookup"]


class InvoiceEvidence(BaseModel):
    model_config = ConfigDict(strict=True)

    id: int
    invoice_number: str
    status: str


class AskResponse(BaseModel):
    answer: str
    invoice_id: int
    status: str


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest, caller: PilotCaller) -> AskResponse:
    if caller is None:
        raise HTTPException(503, "Configure EADP_AUTH_KEY_FILE to enable /ask")

    messages = [
        {
            "role": "system",
            "content": (
                "For an invoice status lookup, call get_invoice once with the numeric invoice ID. "
                "Use the number in a reference such as ACME-903. For other requests, ask for a numeric "
                "invoice ID without calling a tool. After receiving the tool result, answer the original "
                "question in one complete sentence. Use only the returned invoice number and status."
            ),
        },
        {"role": "user", "content": request.question},
    ]
    invoice_id = plan_invoice_lookup(messages)
    try:
        invoice = InvoiceEvidence.model_validate(get_invoice(invoice_id, token=caller.token))
    except requests.HTTPError as error:
        status = error.response.status_code if error.response is not None else None
        if status == 404:
            raise HTTPException(404, "Invoice not found") from None
        if status == 401:
            raise HTTPException(401, "A valid user token is required", headers={"WWW-Authenticate": "Bearer"}) from None
        raise HTTPException(502, "The invoice API could not complete the lookup") from None
    except (requests.RequestException, ValidationError):
        raise HTTPException(502, "The invoice API did not return usable evidence") from None
    if invoice.id != invoice_id:
        raise HTTPException(502, "The invoice API returned evidence for a different invoice")

    return AskResponse(
        answer=answer_with_invoice(messages, invoice.model_dump()),
        invoice_id=invoice.id,
        status=invoice.status,
    )
