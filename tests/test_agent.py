"""Agent and /agent/diagnose tests that need no embedding model, index or llama-server.

    pytest tests/
"""
import pathlib
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

_stub = types.ModuleType("retrieve")
_stub.retrieve = lambda q, k=3: []
_stub.query_from_events = lambda ev: ""
sys.modules.setdefault("retrieve", _stub)

import agent  # noqa: E402
import tools  # noqa: E402

HITS = [
    {"case_id": "K01", "design": "fifo_a", "root_cause": "latch_inferred", "team_fix": "default_at_top",
     "symptom": "s1", "what_happened": "w1", "team_fix_text": "t1", "score": 0.91},
    {"case_id": "K02", "design": "mux_b", "root_cause": "latch_inferred", "team_fix": "default_at_top",
     "symptom": "s2", "what_happened": "w2", "team_fix_text": "t2", "score": 0.84},
]
LOG = (ROOT / "logs/test/test_01_alu_dec.log").read_text()


class FakeLlama:
    def __init__(self, answer='{"root_cause": "latch_inferred", "fix": "default_at_top"}'):
        self.answer, self.prompts = answer, []

    def __call__(self, messages, url=None):
        self.prompts.append(messages[1]["content"])
        return {"answer": self.answer, "finish": "stop", "model": "/some/dir/stub.gguf",
                "usage": {"prompt_tokens": 100, "completion_tokens": 12}, "timings": {}}


@pytest.fixture(autouse=True)
def stub_retrieval(monkeypatch):
    monkeypatch.setattr(tools, "retrieve", lambda q, k=3: [{**h} for h in HITS[:k]])
    monkeypatch.setattr(tools, "query_from_events", lambda ev: "LATCH Latch inferred")


def test_tools_parse_log_returns_events_and_query():
    r = tools.parse_log(LOG)
    assert {"LATCH", "CASEINCOMPLETE"} <= {e["code"] for e in r["events"]}
    assert r["query"] == "LATCH Latch inferred"


def test_tools_search_cases_keeps_only_case_fields():
    hits = tools.search_cases("LATCH", k=1)
    assert [h["case_id"] for h in hits] == ["K01"]
    assert set(hits[0]) == set(tools.CASE_FIELDS)


def test_agent_runs_tools_in_fixed_order_and_feeds_cases_to_the_model():
    llm = FakeLlama()
    r = agent.diagnose(LOG, k=2, generate=llm)
    assert [s["name"] for s in r["trace"]] == ["parse_log", "search_cases", "llm"]
    assert (r["root_cause"], r["fix"]) == ("latch_inferred", "default_at_top")
    assert "K01" in llm.prompts[0] and "K02" in llm.prompts[0]


def test_agent_rejects_a_log_without_verilator_lines():
    with pytest.raises(ValueError):
        agent.diagnose("hello world\n", generate=FakeLlama())


def test_api_agent_endpoint_returns_trace_and_scores_sample(monkeypatch):
    from fastapi.testclient import TestClient
    import api
    monkeypatch.setattr(api, "_generate", FakeLlama())
    r = TestClient(api.app).post("/agent/diagnose", json={"sample_id": "test_01", "k": 2})
    assert r.status_code == 200
    body = r.json()
    assert [s["name"] for s in body["trace"]] == ["parse_log", "search_cases", "llm"]
    assert body["correct"] is True and body["model"] == "stub.gguf"
    assert [c["case_id"] for c in body["retrieved"]] == ["K01", "K02"]


def test_api_agent_endpoint_rejects_empty_log_and_bad_input(monkeypatch):
    from fastapi.testclient import TestClient
    import api
    monkeypatch.setattr(api, "_generate", FakeLlama())
    c = TestClient(api.app)
    assert c.post("/agent/diagnose", json={"log": "no warnings here"}).status_code == 422
    assert c.post("/agent/diagnose", json={}).status_code == 422


def test_root_serves_the_demo_page():
    from fastapi.testclient import TestClient
    import api
    r = TestClient(api.app).get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "/agent/diagnose" in r.text
