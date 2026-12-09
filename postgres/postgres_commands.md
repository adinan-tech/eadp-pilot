# PostgreSQL 17

Run these commands from the repository root on Linux.

## Create the pod once

```bash
pg_dir="$HOME/.local/share/eadp-pilot/postgres"
mkdir -p "$pg_dir"
if [ ! -s "$pg_dir/password" ]; then
  (umask 077; python3.11 -c 'import secrets; print(secrets.token_hex(24))' > "$pg_dir/password")
fi

podman secret exists eadp-pg17-password ||
  podman secret create eadp-pg17-password "$pg_dir/password"
podman volume exists eadp-pg17-data ||
  podman volume create eadp-pg17-data

podman pod create --name eadp-postgres \
  --infra-image registry.k8s.io/pause:3.9 \
  --publish 127.0.0.1:55432:5432

podman run -d --name eadp-postgres-db --pod eadp-postgres \
  --secret eadp-pg17-password \
  -e POSTGRES_DB=eadp_pilot \
  -e POSTGRES_USER=eadp_pilot \
  -e POSTGRES_PASSWORD_FILE=/run/secrets/eadp-pg17-password \
  -v eadp-pg17-data:/var/lib/postgresql/data \
  docker.io/library/postgres:17
```

## Load and check the sample data

This block waits up to 60 seconds for PostgreSQL, then loads and checks the data.

```bash
timeout 60s bash -c '
  until podman exec eadp-postgres-db pg_isready -h 127.0.0.1 -U eadp_pilot -d eadp_pilot; do
    sleep 1
  done
' &&
  cat postgres/01_schema.sql postgres/02_seed.sql postgres/03_access.sql |
  podman exec -i eadp-postgres-db psql -X -v ON_ERROR_STOP=1 \
    --single-transaction -U eadp_pilot -d eadp_pilot -f - &&
  podman exec eadp-postgres-db psql -U eadp_pilot -d eadp_pilot \
    -c 'SELECT company_id, count(*) FROM public.invoices GROUP BY company_id ORDER BY company_id;'
```

Expect two invoices each for company `42` (Acme) and company `43` (Globex).

## Inspect user access

```bash
podman exec eadp-postgres-db psql -U eadp_pilot -d eadp_pilot \
  -c 'SELECT access.subject AS pilot_user, company.id AS company_id, company.name AS company
      FROM public.user_company_access AS access
      JOIN public.companies AS company ON company.id = access.company_id
      ORDER BY access.subject, company.id;'
```

Expect `user_acme → 42 (Acme)` and `user_globex → 43 (Globex)`.

## Start the existing pod

```bash
podman pod start eadp-postgres
podman exec -it eadp-postgres-db psql -U eadp_pilot -d eadp_pilot
```

Use `\dt` to list tables, `SELECT * FROM public.invoices ORDER BY id;` to see the invoices, and `\q` to exit.
