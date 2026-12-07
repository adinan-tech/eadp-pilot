# EADP Pilot

Phase 1 connects mini-SWE-agent to GIAC and a PostgreSQL sample data source. The first milestone is an agent answer based on invoice data. The next is enforcing the requesting user's access permissions.

## Run locally on Linux

Install Podman, Python 3.10 or later with `venv`, and `curl`. Run the commands from the repository root.

1. [Start PostgreSQL and load the sample data](postgres/postgres_commands.md).
2. Start the REST API.

   ```bash
   python3 -m venv .venv-api
   .venv-api/bin/python -m pip install -r data-api/requirements.txt
   .venv-api/bin/python -m uvicorn app:app --app-dir data-api --host 127.0.0.1 --port 18080
   ```

3. In a second terminal, check that the API returns two invoices for Acme.

   ```bash
   curl -fsS 'http://127.0.0.1:18080/invoices?company_id=42'
   ```

The database, REST endpoints, and direct tool calls have been tested locally. Agent tool integration, the GIAC connection, and per-user access are in progress.

See the [agent setup](agent/README.md) and the [EADP flow](SPEC.md).
