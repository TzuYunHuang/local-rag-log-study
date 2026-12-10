"""Feasibility test for the agent demo: can the local model drive tool calls?

The experiment pipeline always retrieves. Here the model decides: it gets one tool,
search_cases(query), and the loop runs until it answers (max 3 turns).

Needs llama-server started with --jinja (turns the model's tool call into OpenAI format):
    EXTRA_ARGS="--jinja" make serve TAG=f16 LLAMA_CPP_DIR=... MODEL_DIR=...
Run from the repo root:
    python scripts/try_tools.py            # all 10 test logs
    python scripts/try_tools.py test_01    # one log, verbose
"""
import json
import sys
import urllib.request

import rag
from parse_log import parse
from retrieve import retrieve

TOOLS = [{
    "type": "function",
    "function": {
        "name": "search_cases",
        "description": "Search the team's past debug cases for a similar Verilator lint problem. "
                       "Returns the most similar past cases and the fix the team used.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string",
                                     "description": "Warning code and message, e.g. 'LATCH Latch inferred for signal y'"}},
            "required": ["query"],
        },
    },
}]

SYSTEM = (rag.SYSTEM + " You can call search_cases to look up how the team fixed similar problems before. "
          "Call it once with the code and message of the most important warning, then answer.")
CASE_FIELDS = ("case_id", "root_cause", "symptom", "what_happened", "team_fix", "team_fix_text")


def chat(messages):
    body = json.dumps({"messages": messages, "tools": TOOLS, "temperature": 0, "seed": 42,
                       "max_tokens": 256, "cache_prompt": False}).encode()
    req = urllib.request.Request(rag.URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())["choices"][0]


def run_agent(test, verbose=False):
    events = parse(open(rag.ROOT / test["log"], encoding="utf-8").read())
    user = rag.build_messages(events, None)[1]
    messages = [{"role": "system", "content": SYSTEM}, user]
    calls = []
    for _ in range(3):
        ch = chat(messages)
        msg = ch["message"]
        if not msg.get("tool_calls"):
            return {"answer": (msg.get("content") or "").strip(), "calls": calls}
        messages.append(msg)
        for tc in msg["tool_calls"]:
            args = json.loads(tc["function"]["arguments"])
            hits = retrieve(args.get("query", ""), k=3)
            calls.append(args.get("query", ""))
            if verbose:
                print(f"  tool call: {tc['function']['name']}({args})")
            result = [{k: h[k] for k in CASE_FIELDS} for h in hits]
            messages.append({"role": "tool", "tool_call_id": tc.get("id", ""), "content": json.dumps(result)})
    return {"answer": "", "calls": calls}


if __name__ == "__main__":
    want = sys.argv[1:]
    tests = [t for t in json.load(open(rag.ROOT / "eval/gold.json", encoding="utf-8")) if not want or t["id"] in want]
    rows = []
    for t in tests:
        r = run_agent(t, verbose=bool(want))
        rc, fix = rag.parse_answer(r["answer"])
        ok = rc == t["root_cause"] and fix == t["team_fix"]
        rows.append((t["id"], len(r["calls"]), rc, fix, ok))
        print(f"{t['id']}  calls={len(r['calls'])}  root_cause={rc or '-':18} fix={fix or '-':26} {'OK' if ok else 'WRONG'}")
        if want or not r["calls"]:
            print(f"  raw answer: {r['answer'][:200]!r}")
    n = len(rows)
    print(f"\ncalled the tool : {sum(1 for x in rows if x[1] > 0)}/{n}")
    print(f"root cause + fix: {sum(1 for x in rows if x[4])}/{n}   (fixed pipeline with retrieval: 10/10, model alone: 4/10)")
