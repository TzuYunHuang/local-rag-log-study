# RAG for EDA Log Diagnosis

Can retrieving similar past cases help a local model diagnose a Verilator lint log?
Companion to [rag-quant](https://github.com/TzuYunHuang/local-rag-quant-study): same conventions (llama.cpp server, bge-small + FAISS, temperature 0, seed 42,
frozen retrieval shared by all runs, rule-based scoring), different question.

**Status: F16 results for both modes are in the Results section.** Other quantization levels have not been run.

## Pipeline

![Pipeline: past cases are indexed once; each test log is parsed, optionally retrieves top-3 past cases, and goes through the same prompt and model](docs/pipeline.svg)

Each test log comes from a small Verilog design with one injected fault, linted by Verilator.

Only retrieval differs between the two modes. The model, prompt, sampling and the parsed events are identical.

## Setup

| Item | Choice |
|---|---|
| Tool | Verilator (`--lint-only -Wall`), real runs. Only the Verilator log is used |
| Test set | 10 designs, one injected fault each: latch inferred (`LATCH`), missing module (`MODMISSING`), width mismatch (`WIDTHTRUNC`), port mismatch (`PINMISSING`), combinational loop (`UNOPTFLAT`), 2 per class, plus an unused input as noise |
| Knowledge base | 19 past cases from 19 different designs (3 per fault class, plus 4 for two other classes that are never the answer). Each case: symptom (from the real Verilator log), what happened, the fix used. No test design appears in the knowledge base (checked in `tests/`) |
| Retrieval | `BAAI/bge-small-en-v1.5`, FAISS `IndexFlatIP`, top-3. Query = code + message of the actionable events (harmless noise like unused signals is dropped). Results are frozen in `eval/contexts_retrieved.json` and reused for every model version |
| Generation | `llama-server -c 4096 -ngl 99`, temperature 0, seed 42, max 256 tokens, fixed system prompt, same model tags as rag-quant (`f16`, `q8_0`, `q4_k_m`, ...) |
| Answer format | JSON with a `root_cause` id (7 options) and a `fix` id (3 options per root cause) |
| Scoring | Exact match against `eval/gold.json`, no manual review. Three numbers: root cause, fix, both |

### What "fix" measures
Each fault class has three plausible fixes, and exactly one is the **team convention** (for example: "assign a default at the top of the block" rather than "add an else").
The conventions are written in the past cases. Without them the model can only guess among plausible fixes; with retrieval it can read the convention.

## Reproduce

```bash
pip install -r requirements.txt
make index                                     # embed the 19 cases
make serve TAG=f16 LLAMA_CPP_DIR=... MODEL_DIR=...   # own terminal, leave running
make eval TAG=f16                              # 10 logs x {none, retrieved}
make report                                    # table -> analysis/results_table.md
make test                                      # unit tests, no models needed
```

Logs and gold answers are already generated. `make data` regenerates them (needs `brew install verilator`).

## HTTP API (demo)

A thin FastAPI layer (`scripts/api.py`) runs the same pipeline as a service. It reuses `parse_log.py`, `retrieve.py` and `rag.py`
unchanged, so it uses the same retrieval, prompt and generation settings (temperature 0, seed 42) as the experiment.

![HTTP API request flow: client, POST /diagnose, parse, retrieve top-k, prompt, llama-server, JSON](docs/api_flow.svg)

```bash
make serve TAG=f16 LLAMA_CPP_DIR=... MODEL_DIR=...   # terminal 1: the LLM
make api                                             # terminal 2: the API on http://127.0.0.1:8001 (docs at /docs)

# one of the 10 test logs, with and without retrieval side by side
curl -s -X POST http://127.0.0.1:8001/diagnose -H "Content-Type: application/json" \
  -d '{"sample_id": "test_01", "mode": "both"}'

# your own log
curl -s -X POST http://127.0.0.1:8001/diagnose -H "Content-Type: application/json" \
  -d "$(python -c 'import json,sys; print(json.dumps({"log": open(sys.argv[1]).read()}))' logs/test/test_01_alu_dec.log)"
```

| Endpoint | Purpose |
|---|---|
| `GET /health` | API liveness and whether `llama-server` is reachable |
| `GET /samples`, `GET /samples/{id}` | The 10 test logs |
| `POST /diagnose` | Body: `log` (raw Verilator text) **or** `sample_id`; optional `mode` (`retrieved` default, `none`, `both`) and `k` (1-5, default 3). Returns the parsed `events`, the retrieval `query`, and per mode: retrieved cases with scores, `root_cause` / `fix`, raw `answer`, token counts and timing. For sample logs it also returns the gold answer and whether the answer matched |

Notes: the quantization level is fixed by the `llama-server` you start (restart with another `TAG` to switch), and one server handles one request at a time.
The experiment used the frozen retrieval results in `eval/contexts_retrieved.json`; the API retrieves live from `index.faiss`.
It runs on port 8001 so it does not collide with the rag-quant API on 8000. If `llama-server` is not running, `/diagnose` returns HTTP 503 with the command to start it.
`make test` checks the API with mocks, without models. This is a demo service: no authentication, batching or concurrency handling.

## Agent demo and MCP server

The same two functions (`scripts/tools.py`) sit behind two front ends:

```
parse_log(log)          raw Verilator log -> events + a retrieval query (harmless noise dropped)
search_cases(query, k)  top-k most similar past team cases (FAISS + bge-small), with scores
```

![One tool set, two front ends: a web page calls the FastAPI agent and Claude Code calls the MCP server; both use tools.py, which searches the FAISS index](docs/tools_flow.svg)

**Agent (`scripts/agent.py`)**: `POST /agent/diagnose` runs `parse_log` -> `search_cases` -> one LLM call and returns the answer together with a trace of every step (arguments, summary, milliseconds).
`make api` also serves a small demo page at `http://127.0.0.1:8001/` that shows the trace for any pasted log or sample.

The tool sequence is fixed in code, not chosen by the model. In a feasibility test (`scripts/try_tools.py`, started with `EXTRA_ARGS="--jinja" make serve ...`), the 3B model called the retrieval tool in only 5 of 10 logs and got 4/10 right, the same as no retrieval, often because it queried the harmless `UNUSEDSIGNAL` warning. The model keeps the part it is good at: reading the events plus the retrieved cases and writing the answer.

**MCP server (`scripts/mcp_server.py`)**: exposes the same two tools over stdio, so an MCP client (Claude Code, Claude Desktop) can call them. Here the *client's* model decides when to call them. It is started by the client, not by hand.

```bash
python scripts/try_mcp.py                                  # act as a client: list the tools, call both on one log
claude mcp add rag-log -- python /path/to/scripts/mcp_server.py   # register with Claude Code (use the Python that has `mcp` installed)
```

`make test` covers the agent, the API and the MCP server with mocks, without models.

## Results

Qwen2.5-3B, F16, 10 logs (`make report`):

| Version | Mode | Root cause | Fix follows convention | Both |
|---|---|---|---|---|
| f16 | none | 6/10 | 4/10 | 4/10 |
| f16 | retrieved | 10/10 | 10/10 | 10/10 |

Retrieval: a same-class case was in the top-3 for 10/10 logs.

- Without retrieval the model misread 4 of 10 logs: it answered `unused_signal` or `undefined_module` for latch and combinational-loop logs, and chose a plausible but non-convention fix for both port-mismatch logs.
- With retrieval, all 10 root causes and all 10 fixes matched.
- Only the F16 model was run.

## Limitations

- **The knowledge base and the team conventions are written for this experiment.** A better score with retrieval shows that the model can pick up a convention it could not know, not that RAG improves diagnosis of real EDA logs.
- 10 logs, 5 fault classes, one fault per log: a small-scale check of the idea. Only Verilator is used, so a class that Verilator's lint does not flag (for example multiple drivers in these designs) is not part of the test.
- The knowledge base cases come from the same Verilator warning codes as the test logs, so retrieval is close to matching warning codes; this shows the idea works on a clean, small case, not how it would do on messy real logs.
- The model sees the harmless `UNUSEDSIGNAL` warning in every log; it was often distracted by it without retrieval.
- In a real deployment the knowledge base would be the team's past debug records and internal documents.
