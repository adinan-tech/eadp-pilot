import os
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI, HTTPException
from psycopg.rows import DictRow, dict_row
from pydantic import BaseModel, Field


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


def get_connection() -> Iterator[psycopg.Connection[DictRow]]:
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


Database = Annotated[psycopg.Connection[DictRow], Depends(get_connection)]


@app.get("/companies", response_model=list[Company])
def list_companies(db: Database) -> list[DictRow]:
    return db.execute("SELECT id, name FROM public.companies ORDER BY id").fetchall()


@app.get("/companies/{company_id}", response_model=Company)
def get_company(company_id: RecordId, db: Database) -> DictRow:
    company = db.execute(
        "SELECT id, name FROM public.companies WHERE id = %s", (company_id,)
    ).fetchone()
    if company is None:
        raise HTTPException(404, "Company not found")
    return company


@app.get("/invoices", response_model=list[Invoice])
def list_invoices(db: Database, company_id: RecordId | None = None) -> list[DictRow]:
    if company_id is None:
        return db.execute(INVOICE_SELECT + " ORDER BY id").fetchall()
    return db.execute(
        INVOICE_SELECT + " WHERE company_id = %s ORDER BY id", (company_id,)
    ).fetchall()


@app.get("/invoices/{invoice_id}", response_model=Invoice)
def get_invoice(invoice_id: RecordId, db: Database) -> DictRow:
    invoice = db.execute(INVOICE_SELECT + " WHERE id = %s", (invoice_id,)).fetchone()
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    return invoice
