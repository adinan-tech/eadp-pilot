# Agent setup

Run these commands from the repository root on Linux. Install Git, Python 3.10 or later with `venv`, and Ollama. Start Ollama with `ollama serve` if it is not already running.

## Run mini-SWE-agent with Ollama

```bash
ollama pull qwen2.5:1.5b-instruct
python3 -m venv .venv-agent
.venv-agent/bin/python -m pip install requests \
  'git+https://github.com/SWE-agent/mini-swe-agent.git@04d809ceab9df28f9adaed044884180159172930'
.venv-agent/bin/mini -c mini_textbased.yaml \
  -c model.cost_tracking=ignore_errors \
  -c model.model_kwargs.api_base=http://127.0.0.1:11434 \
  -m ollama_chat/qwen2.5:1.5b-instruct
```

Ask the agent to run `printf 'EADP_AGENT_OK\\n'` and check its proposed command before approving. The expected output is `EADP_AGENT_OK`.

## Test the REST tools directly

Start the [pilot API](../README.md#run-locally-on-linux), then run:

```bash
PYTHONPATH=agent .venv-agent/bin/python - <<'PY'
from data_api_tools import execute_tool

print(execute_tool("list_companies", {}))
print(execute_tool("get_company", {"company_id": 42}))
print(execute_tool("list_invoices", {"company_id": 42}))
print(execute_tool("get_invoice", {"invoice_id": 903}))
PY
```

[`data_api_tools.py`](data_api_tools.py) provides the tool names, descriptions, argument schemas, and REST calls. The default API URL is `http://127.0.0.1:18080`. Set `EADP_DATA_API_URL` before running the tools to use another address.

The tool dispatch loop and GIAC connection are pending. The Ollama smoke test and direct REST calls run independently.
