"""Score every outputs/<tag>__<mode>.jsonl against eval/gold.json and print one table.
Scoring is rule-based (ids are matched exactly), so no manual review is needed."""
import json, pathlib, glob, os

ROOT = pathlib.Path(__file__).resolve().parent.parent
gold = {t["id"]: t for t in json.load(open(ROOT / "eval/gold.json", encoding="utf-8"))}
cases = {c["case_id"]: c for c in map(json.loads, open(ROOT / "kb/cases.jsonl", encoding="utf-8"))}
ORDER = ["f16", "q8_0", "q4_k_m", "q2_k", "7b_q4_k_m"]

def load():
    res = {}
    for p in glob.glob(str(ROOT / "outputs/*__*.jsonl")):
        tag, mode = os.path.basename(p)[:-6].split("__")
        res[(tag, mode)] = [json.loads(l) for l in open(p, encoding="utf-8")]
    return res

def score(rows):
    n = len(rows)
    rc = sum(r["pred_root_cause"] == gold[r["qid"]]["root_cause"] for r in rows)
    fx = sum(r["pred_fix"] == gold[r["qid"]]["team_fix"] for r in rows)
    both = sum(r["pred_root_cause"] == gold[r["qid"]]["root_cause"] and r["pred_fix"] == gold[r["qid"]]["team_fix"] for r in rows)
    return n, rc, fx, both

if __name__ == "__main__":
    res = load()
    tags = [t for t in ORDER if any(k[0] == t for k in res)]
    lines = ["| Version | Mode | Root cause | Fix follows convention | Both |", "|---|---|---|---|---|"]
    for t in tags:
        for mode in ("none", "retrieved"):
            if (t, mode) in res:
                n, rc, fx, both = score(res[(t, mode)])
                lines.append(f"| {t} | {mode} | {rc}/{n} | {fx}/{n} | {both}/{n} |")
    ctx = ROOT / "eval/contexts_retrieved.json"
    if ctx.exists():
        frozen = json.load(open(ctx))
        hit = sum(any(cases[c]["root_cause"] == gold[q]["root_cause"] for c in ids) for q, ids in frozen.items())
        lines.append(f"\nRetrieval: a same-class case was in the top-3 for {hit}/{len(frozen)} logs.")
    out = "\n".join(lines); print(out)
    (ROOT / "analysis").mkdir(exist_ok=True)
    (ROOT / "analysis/results_table.md").write_text(out + "\n", encoding="utf-8")
