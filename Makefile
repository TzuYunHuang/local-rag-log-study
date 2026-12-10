# Reproduction entry points. Run from the repo root.
# Set these for serve (env vars or on the command line):
#   make serve LLAMA_CPP_DIR=/path/to/llama.cpp MODEL_DIR=/path/to/models TAG=f16
LLAMA_CPP_DIR ?=
MODEL_DIR     ?=
export LLAMA_CPP_DIR MODEL_DIR
PY  ?= python
TAG ?= f16
PORT ?= 8001

.PHONY: help data index serve api eval report test

help:
	@echo "make data              regenerate designs, logs, KB and gold (needs verilator ; the repo already contains the output)"
	@echo "make index             embed the past cases, build index.faiss"
	@echo "make serve TAG=f16     start llama-server (leave running in its own terminal)"
	@echo "make api               start the demo HTTP API on port $(PORT) (docs at /docs; needs make serve running)"
	@echo "make eval TAG=f16      run the 10 logs in two modes: none and retrieved (server must be running)"
	@echo "make report            score all outputs/ and print one table"
	@echo "make test              unit tests (no models needed)"

data:
	$(PY) scripts/gen_dataset.py

index:
	$(PY) scripts/build_index.py

serve:
	bash scripts/serve.sh $(TAG)

api:
	$(PY) -m uvicorn api:app --app-dir scripts --host 127.0.0.1 --port $(PORT)

eval:
	$(PY) scripts/run_eval.py $(TAG)

report:
	$(PY) scripts/score_report.py

test:
	$(PY) -m pytest -q tests/
