"""Thin HTTP API around the rag-log pipeline (demo).

    client -> POST /diagnose -> parse() -> retrieve() -> build_messages() -> llama-server -> JSON

It reuses scripts/parse_log.py, scripts/retrieve.py and scripts/rag.py unchanged, so the API runs the
same parsing, retrieval, prompt and generation settings (temperature 0, seed 42) as the experiment.
The LLM runs in a separate llama-server process; the quantization level is chosen when you start it
(make serve TAG=...), not per request.

Run from the repo root:  make api      (interactive docs at http://127.0.0.1:8001/docs)
"""
import json
import os
import time
import urllib.error
import urllib.request
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

import agent
import rag  # scripts/ is on sys.path when started via `make api` or the tests
from parse_log import parse

LLAMA_URL = os.environ.get("LLAMA_SERVER_URL", rag.URL)
HEALTH_URL = LLAMA_URL.split("/v1/")[0] + "/health"
GOLD = {g["id"]: g for g in json.load(open(rag.ROOT / "eval/gold.json", encoding="utf-8"))}

app = FastAPI(title="RAG for EDA log diagnosis (demo)", version="1.0")


class DiagnoseRequest(BaseModel):
    # Swagger (/docs) pre-fills the request body from this example, so "Try it out" works without editing.
    model_config = {"json_schema_extra": {"examples": [{"sample_id": "test_01", "mode": "both", "k": 3}]}}

    log: Optional[str] = Field(default=None, max_length=50000, description="Raw Verilator lint log text.")
    sample_id: Optional[str] = Field(default=None, description="One of the 10 test logs, e.g. test_01 (see GET /samples).")
    mode: Literal["retrieved", "none", "both"] = Field(
        default="retrieved", description="retrieved = events + top-k past cases; none = events only; both = run the two for comparison.")
    k: int = Field(default=3, ge=1, le=5, description="Number of past cases to retrieve (the experiment used 3).")

    @model_validator(mode="after")
    def _one_input(self):
        if (self.log is None) == (self.sample_id is None):
            raise ValueError("send exactly one of 'log' or 'sample_id'")
        return self


class Event(BaseModel):
    tool: str
    severity: str
    code: str
    file: str
    line: int
    message: str


class Case(BaseModel):
    case_id: str
    design: str
    root_cause: str
    team_fix: str
    score: float


class Timing(BaseModel):
    retrieval_ms: int
    generation_ms: int


class Result(BaseModel):
    mode: Literal["retrieved", "none"]
    retrieved: list[Case]
    root_cause: str = Field(description="Parsed from the model answer; empty string if no valid id was found.")
    fix: str
    answer: str = Field(description="Raw model output.")
    correct: Optional[bool] = Field(description="Exact match against the gold answer; only set for sample logs.")
    finish_reason: str
    prompt_tokens: int
    completion_tokens: int
    timing: Timing


class DiagnoseResponse(BaseModel):
    source: str
    events: list[Event]
    query: str = Field(description="Text used for retrieval: code + message of the actionable events (noise dropped).")
    gold: Optional[dict] = None
    model: str
    results: list[Result]


def _llama_up():
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def _ms(t0, t1):
    return int((t1 - t0) * 1000)


def _generate(messages):
    try:
        return rag.generate(messages, url=LLAMA_URL)
    except urllib.error.HTTPError as e:
        raise HTTPException(502, f"llama-server returned HTTP {e.code}")
    except (urllib.error.URLError, ConnectionError):
        raise HTTPException(503, f"llama-server is not reachable at {LLAMA_URL}. Start it with: make serve TAG=f16")
    except TimeoutError:
        raise HTTPException(504, "llama-server timed out")


@app.get("/", include_in_schema=False)
def index():
    """The demo web page (web/index.html)."""
    return FileResponse(rag.ROOT / "web/index.html")


@app.get("/health")
def health():
    """API liveness plus whether llama-server is reachable."""
    return {"status": "ok", "llama_server": "up" if _llama_up() else "down"}


@app.get("/samples")
def samples():
    """The 10 test logs (the experiment's test set)."""
    return [{"id": g["id"], "design": g["design"]} for g in GOLD.values()]


@app.get("/samples/{sample_id}")
def sample_log(sample_id: str):
    """Raw text of one test log."""
    g = GOLD.get(sample_id)
    if g is None:
        raise HTTPException(404, f"unknown sample_id '{sample_id}'")
    return {"id": sample_id, "design": g["design"], "log": (rag.ROOT / g["log"]).read_text(encoding="utf-8")}


@app.post("/diagnose", response_model=DiagnoseResponse)
def diagnose(req: DiagnoseRequest):
    gold = None
    if req.sample_id is not None:
        gold = GOLD.get(req.sample_id)
        if gold is None:
            raise HTTPException(404, f"unknown sample_id '{req.sample_id}'")
        text, source = (rag.ROOT / gold["log"]).read_text(encoding="utf-8"), f"sample:{req.sample_id}"
    else:
        text, source = req.log, "pasted"

    events = parse(text)
    if not events:
        raise HTTPException(422, "No Verilator warning or error lines found in the log (expected lines like '%Warning-LATCH: file.v:2:3: ...').")
    query = rag.query_from_events(events)

    modes = ["none", "retrieved"] if req.mode == "both" else [req.mode]
    hits, retrieval_ms = [], 0
    if "retrieved" in modes:
        t0 = time.perf_counter()
        hits = rag.retrieve(query, k=req.k)
        retrieval_ms = _ms(t0, time.perf_counter())

    results, model = [], ""
    for mode in modes:
        t0 = time.perf_counter()
        out = _generate(rag.build_messages(events, hits if mode == "retrieved" else None))
        gen_ms = _ms(t0, time.perf_counter())
        rc, fix = rag.parse_answer(out["answer"])
        model = os.path.basename(out["model"])  # file name only, not the local path
        results.append(Result(
            mode=mode,
            retrieved=[Case(**{k: h[k] for k in ("case_id", "design", "root_cause", "team_fix", "score")}) for h in hits] if mode == "retrieved" else [],
            root_cause=rc, fix=fix, answer=out["answer"],
            correct=(rc == gold["root_cause"] and fix == gold["team_fix"]) if gold else None,
            finish_reason=out["finish"], prompt_tokens=out["usage"]["prompt_tokens"],
            completion_tokens=out["usage"]["completion_tokens"],
            timing=Timing(retrieval_ms=retrieval_ms if mode == "retrieved" else 0, generation_ms=gen_ms)))
    return DiagnoseResponse(
        source=source, events=[Event(**e) for e in events], query=query, model=model, results=results,
        gold={"root_cause": gold["root_cause"], "team_fix": gold["team_fix"]} if gold else None)


class AgentRequest(BaseModel):
    model_config = {"json_schema_extra": {"examples": [{"sample_id": "test_01", "k": 3}]}}

    log: Optional[str] = Field(default=None, max_length=50000, description="Raw Verilator lint log text.")
    sample_id: Optional[str] = Field(default=None, description="One of the 10 test logs, e.g. test_01 (see GET /samples).")
    k: int = Field(default=3, ge=1, le=5, description="Number of past cases to retrieve.")

    @model_validator(mode="after")
    def _one_input(self):
        if (self.log is None) == (self.sample_id is None):
            raise ValueError("send exactly one of 'log' or 'sample_id'")
        return self


class Step(BaseModel):
    name: str
    args: dict
    summary: str
    ms: int


class AgentResponse(BaseModel):
    source: str
    trace: list[Step] = Field(description="Every tool call and the LLM call, in order, with timings.")
    events: list[Event]
    retrieved: list[Case]
    root_cause: str
    fix: str
    answer: str = Field(description="Raw model output.")
    correct: Optional[bool] = Field(description="Exact match against the gold answer; only set for sample logs.")
    gold: Optional[dict] = None
    model: str


@app.post("/agent/diagnose", response_model=AgentResponse)
def agent_diagnose(req: AgentRequest):
    """Run the agent: parse_log -> search_cases -> LLM, and return the trace of each step."""
    gold = None
    if req.sample_id is not None:
        gold = GOLD.get(req.sample_id)
        if gold is None:
            raise HTTPException(404, f"unknown sample_id '{req.sample_id}'")
        text, source = (rag.ROOT / gold["log"]).read_text(encoding="utf-8"), f"sample:{req.sample_id}"
    else:
        text, source = req.log, "pasted"
    try:
        r = agent.diagnose(text, k=req.k, generate=_generate)
    except ValueError:
        raise HTTPException(422, "No Verilator warning or error lines found in the log (expected lines like '%Warning-LATCH: file.v:2:3: ...').")
    return AgentResponse(
        source=source, trace=[Step(**s) for s in r["trace"]], events=[Event(**e) for e in r["events"]],
        retrieved=[Case(**{k: h[k] for k in ("case_id", "design", "root_cause", "team_fix", "score")}) for h in r["retrieved"]],
        root_cause=r["root_cause"], fix=r["fix"], answer=r["answer"],
        correct=(r["root_cause"] == gold["root_cause"] and r["fix"] == gold["team_fix"]) if gold else None,
        gold={"root_cause": gold["root_cause"], "team_fix": gold["team_fix"]} if gold else None,
        model=os.path.basename(r["model"]))
