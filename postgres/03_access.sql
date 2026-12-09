CREATE TABLE IF NOT EXISTS public.user_company_access (
    subject text NOT NULL,
    company_id bigint NOT NULL REFERENCES public.companies (id),
    PRIMARY KEY (subject, company_id)
);

INSERT INTO public.user_company_access (subject, company_id)
VALUES ('user_acme', 42), ('user_globex', 43)
ON CONFLICT DO NOTHING;
