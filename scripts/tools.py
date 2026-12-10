"""The two tools of the diagnosis agent.

One implementation, two front ends: scripts/agent.py (used by the FastAPI endpoint) and, later,
the MCP server. Both call these functions, so the behaviour is identical.

    parse_log(log)            raw Verilator log text -> events + the retrieval query
    search_cases(query, k)    top-k most similar past team cases (FAISS + bge-small)
"""
from parse_log import parse
from retrieve import retrieve, query_from_events

# Fields the prompt builder (rag.build_messages) and the UI need from each past case.
CASE_FIELDS = ("case_id", "design", "root_cause", "symptom", "what_happened",
               "team_fix", "team_fix_text", "score")


def parse_log(log: str) -> dict:
    """Parse a raw Verilator lint log into structured events.

    The query is built from the actionable events only (harmless noise such as unused signals is
    dropped), so it points at the real problem. Returns {"events", "query"}.
    """
    events = parse(log)
    return {"events": events, "query": query_from_events(events) if events else ""}


def search_cases(query: str, k: int = 3) -> list:
    """Search the team's past debug cases for a similar problem; returns the top-k with scores."""
    return [{f: h[f] for f in CASE_FIELDS} for h in retrieve(query, k=k)]
