# Agent setup

Run these commands from the repository root after installing the [Linux dependencies](../README.md#2-install-dependencies-and-clone-the-repo).

## Install and start Ollama

```bash
ollama_installer=$(mktemp)
curl -fsSL https://ollama.com/install.sh -o "$ollama_installer" &&
  sh "$ollama_installer"
rm -f -- "$ollama_installer"
sudo systemctl enable --now ollama
curl -fsS http://127.0.0.1:11434/api/tags
ollama pull qwen3:4b-instruct
```

[Ollama Linux installation guide](https://docs.ollama.com/linux)

## Run mini-SWE-agent with Ollama

```bash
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

## Ask about an invoice

Keep the [pilot API](../README.md#4-start-and-test-the-rest-api) running. Exit the previous agent session and run this block from the repository root.

```bash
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

## Test the REST tools directly

Keep the [pilot API](../README.md#4-start-and-test-the-rest-api) running. Run:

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

Native tool dispatch and the GIAC connection are pending.
