# Interactive mini-SWE-agent demo

This optional terminal demo starts after step 7 of the [main README](../README.md#run-locally-on-linux). Reuse PostgreSQL, Ollama, the downloaded model, and `.venv-api` from that setup. Stop the HTTP agent on port 18081 with Ctrl+C in the second SSH session before continuing.

## 1. Install and test mini-SWE-agent

Use the third SSH session from the HTTP pilot. If you open a new session, the first command takes you back to the repo.

```bash
cd ~/eadp-pilot
python3.11 -m venv .venv-agent
.venv-agent/bin/python -m pip install requests \
  'git+https://github.com/SWE-agent/mini-swe-agent.git@04d809ceab9df28f9adaed044884180159172930'
.venv-agent/bin/mini -c mini_textbased.yaml \
  --model-class litellm_textbased \
  -c model.cost_tracking=ignore_errors \
  -c model.model_kwargs.api_base=http://127.0.0.1:11434 \
  -m ollama_chat/qwen3:4b-instruct
```

When prompted, enter `Run printf 'EADP_AGENT_OK\n' and tell me what it prints.` Check the proposed command before approving it. Expect `EADP_AGENT_OK`, then exit the agent with Ctrl+C.

## 2. Start the data API for the interactive demo

Go back to the first SSH session, where the authenticated API is running. Stop it with Ctrl+C, then run:

```bash
cd ~/eadp-pilot
env -u EADP_AUTH_KEY_FILE .venv-api/bin/python -m uvicorn app:app \
  --app-dir data-api --host 127.0.0.1 --port 18080
```

Keep this API running while you try the interactive demo.

## 3. Ask about an invoice

Return to the terminal where you installed mini-SWE-agent and run:

```bash
cd ~/eadp-pilot
export PYTHONPATH="$PWD/agent"

tool_catalog=$(.venv-agent/bin/python -c \
  'import json; from data_api_tools import TOOL_DEFINITIONS; print(json.dumps(TOOL_DEFINITIONS))')

task_template=$(cat <<'EOF'
Answer this question: {{ task }}

Choose the appropriate tool and arguments from the catalog below.
To call a tool, use this Bash command, substituting the name and arguments:
.venv-agent/bin/python -c 'from data_api_tools import execute_tool; print(execute_tool("TOOL_NAME", {"ARG": 123}))'

After reading the result, submit the answer with:
printf '%s\n' 'COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT' 'YOUR_ANSWER'
EOF
)

.venv-agent/bin/mini -c mini_textbased.yaml \
  --model-class litellm_textbased \
  -c model.cost_tracking=ignore_errors \
  -c model.model_kwargs.api_base=http://127.0.0.1:11434 \
  -c "agent.instance_template=$task_template"$'\n\n'"Tool catalog: $tool_catalog" \
  -m ollama_chat/qwen3:4b-instruct
```

At `What do you want to do?`, enter:

> Care este statusul facturii 903? Răspunde în română, într-o propoziție completă.

1. Check that the agent proposes `execute_tool("get_invoice", {"invoice_id": 903})`, then press Enter. The API result should include `ACME-903` and `on_hold`.
2. The agent submits its answer with a `printf` command. Check and approve the proposed command. The VM test produced `Statusul facturii 903 este on_hold.`
3. At `Agent wants to finish`, press Enter to exit. If a format error appears before submission, let the agent retry.

## 4. Test the REST tools directly

After exiting the agent, run in the same terminal:

```bash
PYTHONPATH=agent .venv-agent/bin/python - <<'PY'
from data_api_tools import execute_tool

assert [row["id"] for row in execute_tool("list_companies", {})] == [42, 43]
assert execute_tool("get_company", {"company_id": 42})["name"] == "Acme"
assert [row["id"] for row in execute_tool("list_invoices", {"company_id": 42})] == [903, 904]
assert execute_tool("get_invoice", {"invoice_id": 903})["company_id"] == 42
print("All four REST tools passed.")
PY
```

[`data_api_tools.py`](data_api_tools.py) provides the tool names, descriptions, argument schemas, and REST calls. The default API URL is `http://127.0.0.1:18080`. Set `EADP_DATA_API_URL` before running the tools to use another address.

To return to the authenticated HTTP pilot, stop the demo API with Ctrl+C in the first terminal. Then [start the authenticated invoice API](../README.md#start-the-authenticated-invoice-api), [start the HTTP agent](../README.md#6-start-the-http-agent), and [repeat the two-user test](../README.md#7-send-the-same-question-as-both-users).
