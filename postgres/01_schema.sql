CREATE TABLE IF NOT EXISTS public.companies (
    id bigint PRIMARY KEY,
    name text NOT NULL
);

CREATE TABLE IF NOT EXISTS public.invoices (
    id bigint PRIMARY KEY,
    company_id bigint NOT NULL REFERENCES public.companies (id),
    invoice_number text NOT NULL,
    amount numeric(12, 2) NOT NULL,
    currency varchar(3) NOT NULL,
    status text NOT NULL,
    issued_on date NOT NULL,
    UNIQUE (company_id, invoice_number)
);
