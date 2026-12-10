"""API tests that need no embedding model, index or llama-server.

The heavy retrieve module is replaced by a stub before scripts/rag.py imports it, and the calls to
retrieval and llama-server are monkeypatched.

    pytest tests/
"""
import pathlib
import sys
import types
import urllib.error

import pytest
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

_stub = types.ModuleType("retrieve")
_stub.retrieve = lambda q, k=3: []
_stub.query_from_events = lambda ev: ""
sys.modules.setdefault("retrieve", _stub)

import api  # noqa: E402
import rag  # noqa: E402

HITS = [
    {"case_id": "K01", "design": "fifo_a", "root_cause": "latch_inferred", "team_fix": "default_at_top",
     "symptom": "s1", "what_happened": "w1", "team_fix_text": "t1", "score": 0.91},
    {"case_id": "K02", "design": "mux_b", "root_cause": "latch_inferred", "team_fix": "default_at_top",
     "symptom": "s2", "what_happened": "w2", "team_fix_text": "t2", "score": 0.84},
]
LATCH_LOG = "%Warning-LATCH: top.v:2:3: Latch inferred for signal 'y' (not all control paths assign)\n"


class FakeLlama:
    def __init__(self, answer):
        self.answer, self.prompts = answer, []

    def __call__(self, messages, url=None):
        self.prompts.append(messages[1]["content"])
        return {"answer": self.answer, "finish": "stop", "model": "/some/local/dir/stub.gguf",
                "usage": {"prompt_tokens": 100, "completion_tokens": 12}, "timings": {}}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(rag, "retrieve", lambda q, k=3: HITS[:k])
    monkeypatch.setattr(rag, "query_from_events", lambda ev: "LATCH Latch inferred")
    return TestClient(api.app)


def test_health_reports_llama_down(client, monkeypatch):
    monkeypatch.setattr(api, "_llama_up", lambda: False)
    assert client.get("/health").json() == {"status": "ok", "llama_server": "down"}


def test_samples_lists_the_ten_test_logs(client):
    r = client.get("/samples")
    assert r.status_code == 200 and len(r.json()) == 10
    log = client.get("/samples/test_01").json()["log"]
    assert "LATCH" in log
    assert client.get("/samples/nope").status_code == 404


def test_diagnose_sample_scores_against_gold(client, monkeypatch):
    llama = FakeLlama('{"root_cause": "latch_inferred", "fix": "default_at_top"}')
    monkeypatch.setattr(rag, "generate", llama)
    r = client.post("/diagnose", json={"sample_id": "test_01"})
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "sample:test_01" and body["model"] == "stub.gguf"
    assert {"LATCH", "CASEINCOMPLETE"} <= {e["code"] for e in body["events"]}
    assert body["gold"] == {"root_cause": "latch_inferred", "team_fix": "default_at_top"}
    res = body["results"][0]
    assert res["mode"] == "retrieved" and [c["case_id"] for c in res["retrieved"]] == ["K01", "K02"]
    assert (res["root_cause"], res["fix"], res["correct"]) == ("latch_inferred", "default_at_top", True)
    assert "Similar past cases" in llama.prompts[0]


def test_diagnose_wrong_answer_is_marked_incorrect(client, monkeypatch):
    monkeypatch.setattr(rag, "generate", FakeLlama('{"root_cause": "unused_signal", "fix": "x"}'))
    res = client.post("/diagnose", json={"sample_id": "test_01"}).json()["results"][0]
    assert res["root_cause"] == "unused_signal" and res["correct"] is False


def test_mode_both_runs_none_then_retrieved(client, monkeypatch):
    llama = FakeLlama('{"root_cause": "latch_inferred", "fix": "default_at_top"}')
    monkeypatch.setattr(rag, "generate", llama)
    body = client.post("/diagnose", json={"log": LATCH_LOG, "mode": "both", "k": 1}).json()
    assert [r["mode"] for r in body["results"]] == ["none", "retrieved"]
    assert body["results"][0]["retrieved"] == [] and len(body["results"][1]["retrieved"]) == 1
    assert "Similar past cases" not in llama.prompts[0] and "Similar past cases" in llama.prompts[1]
    assert body["source"] == "pasted" and body["gold"] is None and body["results"][1]["correct"] is None


def test_log_without_verilator_lines_is_rejected(client):
    r = client.post("/diagnose", json={"log": "hello world\nnothing here"})
    assert r.status_code == 422 and "No Verilator" in r.json()["detail"]


def test_exactly_one_input_is_required(client):
    assert client.post("/diagnose", json={}).status_code == 422
    assert client.post("/diagnose", json={"log": LATCH_LOG, "sample_id": "test_01"}).status_code == 422
    assert client.post("/diagnose", json={"sample_id": "nope"}).status_code == 404


def test_llama_server_down_returns_503(client, monkeypatch):
    def boom(messages, url=None):
        raise urllib.error.URLError("refused")
    monkeypatch.setattr(rag, "generate", boom)
    r = client.post("/diagnose", json={"sample_id": "test_01"})
    assert r.status_code == 503 and "make serve" in r.json()["detail"]
