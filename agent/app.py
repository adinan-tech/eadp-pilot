from typing import Annotated, Literal

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, ValidationError

from agent.data_api_tools import MAX_ID, list_invoices
from agent.ollama_invoice import answer_with_invoice, plan_invoice_lookup
from pilot_auth import PilotCaller


app = FastAPI(title="EADP Pilot Agent")


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    label: Literal["invoice_status_lookup"]
    company_id: Annotated[int, Field(strict=True, gt=0, le=MAX_ID)] | None = None


class InvoiceEvidence(BaseModel):
    model_config = ConfigDict(strict=True)

    id: int
    company_id: int
    invoice_number: str
    status: str


InvoiceResults = TypeAdapter(list[InvoiceEvidence])


class AskResponse(BaseModel):
    answer: str
    invoice_id: int
    status: str


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest, caller: PilotCaller) -> AskResponse:
    if caller is None:
        raise HTTPException(503, "Configure EADP_AUTH_KEY_FILE to enable /ask")
    company_id = request.company_id
    if company_id is None or caller.workspace_company_id is None:
        raise HTTPException(422, "Select a supplier before asking about its invoices")
    if company_id != caller.workspace_company_id:
        raise HTTPException(403, "The requested company does not match the verified supplier workspace")

    messages = [
        {
            "role": "system",
            "content": (
                "For an invoice status lookup, call get_invoice once with the numeric invoice ID. "
                "Extract the invoice ID from the user question, including references such as ACME-903. "
                f"The verified supplier workspace has company ID {company_id}. "
                "For other requests, ask for a numeric "
                "invoice ID without calling a tool. After receiving the tool result, answer the original "
                "question in one complete sentence. Use only the returned invoice number and status."
            ),
        },
        {"role": "user", "content": request.question},
    ]
    invoice_id = plan_invoice_lookup(messages)
    try:
        invoices = InvoiceResults.validate_python(list_invoices(company_id, token=caller.token), strict=True)
    except requests.HTTPError as error:
        status = error.response.status_code if error.response is not None else None
        if status == 404:
            raise HTTPException(404, "Invoice not found") from None
        if status == 401:
            raise HTTPException(401, "A valid user token is required", headers={"WWW-Authenticate": "Bearer"}) from None
        raise HTTPException(502, "The invoice API could not complete the lookup") from None
    except (requests.RequestException, ValidationError):
        raise HTTPException(502, "The invoice API did not return usable evidence") from None
    if any(invoice.company_id != company_id for invoice in invoices):
        raise HTTPException(502, "The invoice API returned evidence outside the selected company")
    invoice = next((record for record in invoices if record.id == invoice_id), None)
    if invoice is None:
        raise HTTPException(404, "Invoice not found")

    return AskResponse(
        answer=answer_with_invoice(messages, invoice.model_dump(exclude={"company_id"})),
        invoice_id=invoice.id,
        status=invoice.status,
    )
