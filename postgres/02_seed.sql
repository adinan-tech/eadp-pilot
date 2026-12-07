INSERT INTO public.companies (id, name)
VALUES
    (42, 'Acme'),
    (43, 'Globex')
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.invoices (id, company_id, invoice_number, amount, currency, status, issued_on)
VALUES
    (903, 42, 'ACME-903', 1250.00, 'EUR', 'on_hold', DATE '2026-11-18'),
    (904, 42, 'ACME-904', 480.50, 'EUR', 'open', DATE '2026-11-20'),
    (905, 43, 'GLOBEX-905', 810.00, 'EUR', 'paid', DATE '2026-11-17'),
    (906, 43, 'GLOBEX-906', 240.00, 'EUR', 'open', DATE '2026-11-21')
ON CONFLICT (id) DO NOTHING;
