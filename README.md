# EADP Pilot

Phase 1 connects mini-SWE-agent to GIAC and a PostgreSQL sample data source. The first milestone is an agent answer based on invoice data. The next is enforcing the requesting user's access permissions.

## Run locally on Linux

### 1. Connect to the VM

In OCI, create an Oracle Linux 9 VM with your SSH public key and outbound internet access. From your machine, connect over SSH.

```bash
ssh -i ~/.ssh/id_ed25519 opc@VM_IP
```

Replace the key path and `VM_IP` with your own values. The test services listen on the VM's loopback interface. SSH is the only inbound port needed.

### 2. Install dependencies and clone the repo

```bash
sudo dnf install -y git podman python3.11 python3.11-pip zstd /usr/bin/curl
git clone https://github.com/adinan-tech/eadp-pilot.git
cd eadp-pilot
```

When Git asks for credentials, use your GitHub username and a token with read access to the private repo. [Oracle Linux Python setup](https://docs.oracle.com/en/operating-systems/oracle-linux/9/python/python-InstallingPython.html)

### 3. Create and seed PostgreSQL

Follow [the PostgreSQL commands](postgres/postgres_commands.md) to create the pod, load the sample invoices, and create two access records. `user_acme` can read Acme invoices and `user_globex` can read Globex invoices.

### 4. Install Ollama and download the model

Run [the Ollama install commands](agent/README.md#install-and-start-ollama) on the same VM.

### 5. Start the API with pilot authentication

From the repository root, run:

```bash
python3.11 -m venv .venv-api
.venv-api/bin/python -m pip install -r data-api/requirements.txt

mkdir -p "$HOME/.local/share/eadp-pilot"
export EADP_AUTH_KEY_FILE="$HOME/.local/share/eadp-pilot/ask-signing-key"
if [ ! -s "$EADP_AUTH_KEY_FILE" ]; then
  (umask 077; python3.11 -c 'import secrets; print(secrets.token_hex(32))' > "$EADP_AUTH_KEY_FILE")
fi

.venv-api/bin/python -m uvicorn app:app --app-dir data-api --host 127.0.0.1 --port 18080
```

### 6. Send the same question as both users

Keep the API terminal open. In a second SSH session to the same VM, run:

```bash
cd ~/eadp-pilot
export EADP_AUTH_KEY_FILE="$HOME/.local/share/eadp-pilot/ask-signing-key"

for pilot_user in user_acme user_globex; do
  printf '\n%s\n' "$pilot_user"
  token=$(.venv-api/bin/python data-api/pilot_auth.py "$pilot_user") || break
  printf 'Authorization: Bearer %s\n' "$token" |
    curl -sS -w '\nHTTP %{http_code}\n' http://127.0.0.1:18080/ask \
      -H @- -H 'Content-Type: application/json' \
      --data '{"question":"What is the status of invoice 903?","label":"invoice_status_lookup"}'
done
unset token
```

- `user_acme` gets **HTTP 200** and `Invoice ACME-903 has status on_hold.`
- `user_globex` gets **HTTP 404**. The API uses the same response for invoices outside the user's scope and for missing invoices.

The HTTP pilot uses Ollama to choose the invoice lookup. The API reads within the user's company scope and formats the result. For the separate interactive mini-SWE-agent demo, see the [agent guide](agent/README.md).
