# EADP Pilot

The HTTP pilot uses Ollama to plan and answer invoice questions. A separate data API reads from PostgreSQL and enforces per-user access. GIAC integration is a later milestone.

## Run locally on Linux

Follow steps 1–7 in order to set up the authenticated HTTP pilot and test both users. The interactive mini-SWE-agent demo is optional.

On a VM where the HTTP pilot already ran, stop the old API, run `git pull --ff-only` from `~/eadp-pilot`, and resume at [Start the authenticated invoice API](#start-the-authenticated-invoice-api). Keep your existing PostgreSQL data, model, virtual environment, and signing key.

### 1. Connect to the VM

Use an Oracle Linux 9 VM with your SSH public key, outbound internet access, and sudo access. From your machine, connect over SSH.

```bash
ssh -i ~/.ssh/id_ed25519 opc@VM_IP
```

Replace the key path and `VM_IP` with your own values. The test services listen on the VM's loopback interface. SSH is the only inbound port needed.

### 2. Install dependencies and clone the repo

```bash
sudo dnf install -y git podman python3.11 python3.11-pip zstd /usr/bin/curl
cd ~
git clone https://github.com/adinan-tech/eadp-pilot.git
cd eadp-pilot
```

When Git asks for credentials, use your GitHub username and a token with read access to the private repo. [Oracle Linux Python setup](https://docs.oracle.com/en/operating-systems/oracle-linux/9/python/python-InstallingPython.html)

### 3. Create and seed PostgreSQL

Run [Create the pod once](postgres/postgres_commands.md#create-the-pod-once) and [Load and check the sample data](postgres/postgres_commands.md#load-and-check-the-sample-data). Continue here with step 4. The seed data gives `user_acme` access to Acme invoices and `user_globex` access to Globex invoices.

### 4. Install Ollama and download the model

```bash
ollama_installer=$(mktemp)
curl -fsSL https://ollama.com/install.sh -o "$ollama_installer" &&
  sh "$ollama_installer"
rm -f -- "$ollama_installer"
sudo systemctl enable --now ollama
timeout 60s bash -c 'until curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; do sleep 1; done' &&
  ollama pull qwen3:4b-instruct
```

[Ollama Linux installation guide](https://docs.ollama.com/linux)

### 5. Start the invoice data API

In the first SSH session, prepare the API environment and signing key once:

```bash
python3.11 -m venv .venv-api
.venv-api/bin/python -m pip install -r data-api/requirements.txt

mkdir -p "$HOME/.local/share/eadp-pilot"
export EADP_AUTH_KEY_FILE="$HOME/.local/share/eadp-pilot/ask-signing-key"
if [ ! -s "$EADP_AUTH_KEY_FILE" ]; then
  (umask 077; python3.11 -c 'import secrets; print(secrets.token_hex(32))' > "$EADP_AUTH_KEY_FILE")
fi
```

#### Start the authenticated invoice API

Keep this terminal open while the API runs.

```bash
cd ~/eadp-pilot
export EADP_AUTH_KEY_FILE="$HOME/.local/share/eadp-pilot/ask-signing-key"
.venv-api/bin/python -m uvicorn app:app --app-dir data-api --host 127.0.0.1 --port 18080
```

### 6. Start the HTTP agent

In a second SSH session to the same VM, run:

```bash
cd ~/eadp-pilot
export EADP_AUTH_KEY_FILE="$HOME/.local/share/eadp-pilot/ask-signing-key"
.venv-api/bin/python -m uvicorn agent.app:app --host 127.0.0.1 --port 18081
```

Keep both services running. The agent accepts `POST /ask` on port 18081 and calls the invoice API on port 18080. To choose another installed model, set `EADP_OLLAMA_MODEL` before starting the agent.

### 7. Send the same question as both users

In a third SSH session to the same VM, simulate a request from the Acme supplier page. The JSON body carries `company_id: 42`. The pilot token includes the same company ID as a signed workspace claim.

```bash
cd ~/eadp-pilot
export EADP_AUTH_KEY_FILE="$HOME/.local/share/eadp-pilot/ask-signing-key"

for pilot_user in user_acme user_globex; do
  printf '\n%s\n' "$pilot_user"
  token=$(.venv-api/bin/python -m pilot_auth "$pilot_user" --company-id 42) || break
  printf 'Authorization: Bearer %s\n' "$token" |
    curl -sS -w '\nHTTP %{http_code}\n' http://127.0.0.1:18081/ask \
      -H @- -H 'Content-Type: application/json' \
      --data '{"question":"What is the status of invoice 903?","label":"invoice_status_lookup","company_id":42}'
done
unset token
```

- `user_acme` gets **HTTP 200**, `status: "on_hold"`, and an answer from Ollama.
- `user_globex` gets **HTTP 404**. The API uses the same response for invoices outside the user's scope and for missing invoices.

The agent verifies that the request matches the signed workspace before calling Ollama. It then uses the existing `GET /invoices?company_id=42` endpoint with the user's token. The API applies its existing access rules. The agent gives Ollama the matching invoice status for the final answer.

On a generic page, the app asks the user to select a supplier and establishes that workspace before it sends the request again. In the pilot, an absent workspace returns **HTTP 422** and a company that differs from the signed workspace returns **HTTP 403**. Both cases stop before model or data calls. The signed claim is how the pilot simulates trusted app context. The source API still decides whether the user can read that company's invoices.

For the optional terminal demo, see the [interactive agent guide](agent/README.md).
