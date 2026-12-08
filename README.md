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

### 3. Set up PostgreSQL

Follow [the PostgreSQL commands](postgres/postgres_commands.md) to create the pod, load the sample data, and verify that Acme and Globex each have two invoices.

### 4. Start and test the REST API

From the repository root, run:

```bash
python3.11 -m venv .venv-api
.venv-api/bin/python -m pip install -r data-api/requirements.txt
.venv-api/bin/python -m uvicorn app:app --app-dir data-api --host 127.0.0.1 --port 18080
```

Keep that terminal open. Open a second SSH session to the same VM and run:

```bash
cd ~/eadp-pilot
curl -fsS 'http://127.0.0.1:18080/invoices?company_id=42'
```

Expect invoice IDs `903` and `904`.

### 5. Install Ollama and test the agent and tools

In the second session, follow [the agent setup](agent/README.md). The [invoice test](agent/README.md#ask-about-an-invoice) was run on an OCI VM and returned the status of invoice 903 from PostgreSQL.

The test uses Ollama and runs tool calls through Bash with manual approval. Native tool dispatch, GIAC integration, and per-user access are pending. See the [EADP flow](SPEC.md).
