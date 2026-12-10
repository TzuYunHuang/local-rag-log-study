"""MCP server tests that need no embedding model, index or llama-server.

    pytest tests/
"""
import asyncio
import pathlib
import sys
import types

import pytest

pytest.importorskip("mcp")

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

_stub = types.ModuleType("retrieve")
_stub.retrieve = lambda q, k=3: []
_stub.query_from_events = lambda ev: ""
sys.modules.setdefault("retrieve", _stub)

import mcp_server  # noqa: E402
import tools  # noqa: E402

HIT = {"case_id": "K01", "design": "fifo_a", "root_cause": "latch_inferred", "team_fix": "default_at_top",
       "symptom": "s", "what_happened": "w", "team_fix_text": "t", "score": 0.9}


def test_server_exposes_the_two_tools_with_descriptions():
    listed = asyncio.run(mcp_server.mcp.list_tools())
    assert {t.name for t in listed} == {"parse_log", "search_cases"}
    assert all(t.description for t in listed)


def test_search_cases_clamps_k(monkeypatch):
    seen = []
    monkeypatch.setattr(tools, "retrieve", lambda q, k=3: seen.append(k) or [dict(HIT)])
    mcp_server.search_cases("LATCH", k=99)
    mcp_server.search_cases("LATCH", k=0)
    assert seen == [5, 1]
