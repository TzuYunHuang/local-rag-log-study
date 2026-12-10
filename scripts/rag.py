import json, re, sys, pathlib, urllib.request
from parse_log import parse
from retrieve import retrieve, query_from_events

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = "http://127.0.0.1:8080/v1/chat/completions"
LABELS = json.load(open(ROOT / "eval/labels.json", encoding="utf-8"))
SYSTEM = (
    "You are an EDA debug assistant. You receive parsed events from a Verilator lint log. "
    "Pick the single most likely root cause and the fix. "
    'Answer with one JSON object only: {"root_cause": "<id>", "fix": "<id>"}. Use only the ids listed.'
)

_cases = {c["case_id"]: c for c in map(json.loads, open(ROOT / "kb/cases.jsonl", encoding="utf-8"))}

def options_text(labels=LABELS):
    lines = ["Root causes: " + ", ".join(labels["root_causes"]), "Fix options by root cause:"]
    for rc, opts in labels["fix_options"].items():
        lines.append(f"- {rc}: " + "; ".join(f"{k} ({v})" for k, v in opts.items()))
    return "\n".join(lines)

def build_messages(events, cases=None):
    """cases=None -> condition 'none' (events only); cases=[...] -> condition 'retrieved'."""
    parts = [options_text(), "", "Parsed log events (JSON):", json.dumps(events, indent=1)]
    if cases:
        parts += ["", "Similar past cases from our team (most similar first):"]
        for c in cases:
            parts.append(f"- {c['case_id']} [{c['root_cause']}] symptom: {c['symptom']} | what happened: {c['what_happened']} "
                         f"| fix used: {c['team_fix']} ({c['team_fix_text']})")
    parts += ["", "Answer with the JSON object only."]
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(parts)}]

def generate(messages, url=URL):
    body = json.dumps({"messages": messages, "temperature": 0, "seed": 42,
                       "max_tokens": 256, "cache_prompt": False}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read())
    ch = d["choices"][0]
    return {"answer": ch["message"]["content"].strip(), "finish": ch["finish_reason"],
            "usage": d["usage"], "timings": d.get("timings", {}), "model": d.get("model", "")}

def parse_answer(text, labels=LABELS):
    """Model output -> (root_cause_id, fix_id). Empty string when nothing valid is found."""
    m = re.search(r"\{.*?\}", text, re.S)
    if m:
        try:
            d = json.loads(m.group(0))
            return str(d.get("root_cause", "")).strip(), str(d.get("fix", "")).strip()
        except json.JSONDecodeError:
            pass
    rc = next((x for x in labels["root_causes"] if x in text), "")
    fixes = [f for opts in labels["fix_options"].values() for f in opts]
    return rc, next((f for f in fixes if f in text), "")

def run_one(test, mode="retrieved", k=3, case_ids=None):
    events = parse(open(ROOT / test["log"], encoding="utf-8").read())
    if mode == "none":
        cases = None
    else:
        cases = [_cases[i] for i in (case_ids or [c["case_id"] for c in retrieve(query_from_events(events), k=k)])]
    out = generate(build_messages(events, cases))
    out.update(qid=test["id"], mode=mode, context_ids=[c["case_id"] for c in cases] if cases else [])
    return out

if __name__ == "__main__":
    mode = "none" if "--none" in sys.argv else "retrieved"
    want = [a for a in sys.argv[1:] if not a.startswith("--")]
    tests = {t["id"]: t for t in json.load(open(ROOT / "eval/gold.json", encoding="utf-8"))}
    for qid in want:
        t = tests[qid]; r = run_one(t, mode)
        print("=" * 80); print(f"{qid} [{t['design']}] mode={mode} context={r['context_ids']}")
        print(f"prompt_tokens={r['usage']['prompt_tokens']} gen_tokens={r['usage']['completion_tokens']} finish={r['finish']}")
        print(f"A: {r['answer']}"); print(f"GOLD: {t['root_cause']} / {t['team_fix']}")
