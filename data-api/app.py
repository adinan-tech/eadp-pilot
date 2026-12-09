import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException
from psycopg.rows import DictRow, dict_row
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from invoice_planning import plan_invoice_lookup
from pilot_auth import PilotIdentity


app = FastAPI(title="EADP Pilot Data API")
RecordId = Annotated[int, Field(gt=0, le=9_223_372_036_854_775_807)]
INVOICE_SELECT = """
    SELECT id, company_id, invoice_number, amount, currency, status, issued_on
    FROM public.invoices
"""


class Company(BaseModel):
    id: int
    name: str


class Invoice(BaseModel):
    id: int
    company_id: int
    invoice_number: str
    amount: Decimal
    currency: str
    status: str
    issued_on: date


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    label: Literal["invoice_status_lookup"]


class AskResponse(BaseModel):
    answer: str
    invoice_id: int
    status: str


@contextmanager
def open_connection() -> Iterator[psycopg.Connection[DictRow]]:
    password_file = Path(os.environ.get(
        "PGPASSWORD_FILE", str(Path.home() / ".local/share/eadp-pilot/postgres/password")
    ))
    try:
        connection = psycopg.connect(
            host=os.environ.get("PGHOST", "127.0.0.1"),
            port=os.environ.get("PGPORT", "55432"),
            dbname=os.environ.get("PGDATABASE", "eadp_pilot"),
            user=os.environ.get("PGUSER", "eadp_pilot"),
            password=password_file.read_text(encoding="utf-8").strip(),
            row_factory=dict_row,
            connect_timeout=3,
            options="-c default_transaction_read_only=on",
        )
    except (OSError, psycopg.OperationalError) as exc:
        raise HTTPException(503, "PostgreSQL is unavailable") from exc

    with connection:
        yield connection


def get_connection() -> Iterator[psycopg.Connection[DictRow]]:
    with open_connection() as connection:
        yield connection


Database = Annotated[psycopg.Connection[DictRow], Depends(get_connection)]


def company_scope(column: str, subject: str | None) -> tuple[str, tuple[str, ...]]:
    if subject is None:
        return "TRUE", ()
    return (
        f"{column} IN (SELECT company_id FROM public.user_company_access WHERE subject = %s)",
        (subject,),
    )


@app.get("/companies", response_model=list[Company])
def list_companies(subject: PilotIdentity, db: Database) -> list[DictRow]:
    scope, params = company_scope("id", subject)
    return db.execute(f"SELECT id, name FROM public.companies WHERE {scope} ORDER BY id", params).fetchall()


@app.get("/companies/{company_id}", response_model=Company)
def get_company(company_id: RecordId, subject: PilotIdentity, db: Database) -> DictRow:
    scope, params = company_scope("id", subject)
    company = db.execute(
        f"SELECT id, name FROM public.companies WHERE id = %s AND {scope}", (company_id, *params)
    ).fetchone()
    if company is None:
        raise HTTPException(404, "Company not found")
    return company


@app.get("/invoices", response_model=list[Invoice])
def list_invoices(subject: PilotIdentity, db: Database, company_id: RecordId | None = None) -> list[DictRow]:
    scope, params = company_scope("company_id", subject)
    if company_id is None:
        return db.execute(f"{INVOICE_SELECT} WHERE {scope} ORDER BY id", params).fetchall()
    return db.execute(
        f"{INVOICE_SELECT} WHERE company_id = %s AND {scope} ORDER BY id", (company_id, *params)
    ).fetchall()


@app.get("/invoices/{invoice_id}", response_model=Invoice)
def get_invoice(invoice_id: RecordId, subject: PilotIdentity, db: Database) -> DictRow:
    return read_invoice(invoice_id, subject, db)


def read_invoice(invoice_id: int, subject: str | None, db: psycopg.Connection[DictRow]) -> DictRow:
    scope, params = company_scope("company_id", subject)
    invoice = db.execute(
        f"{INVOICE_SELECT} WHERE id = %s AND {scope}", (invoice_id, *params)
    ).fetchone()
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    return invoice


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest, subject: PilotIdentity) -> AskResponse:
    if subject is None:
        raise HTTPException(503, "Configure EADP_AUTH_KEY_FILE to enable /ask")

    invoice_id = plan_invoice_lookup(request.question)
    with open_connection() as db:
        invoice = read_invoice(invoice_id, subject, db)

    return AskResponse(
        answer=f"Invoice {invoice['invoice_number']} has status {invoice['status']}.",
        invoice_id=invoice_id,
        status=invoice["status"],
    )
