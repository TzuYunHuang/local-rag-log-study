import json, sys, argparse, pathlib, statistics
from rag import build_messages, generate, parse_answer, _cases
from retrieve import retrieve, query_from_events
from parse_log import parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
TAGS = {"f16": "fp16", "q8_0": "q8_0", "q4_k_m": "q4_k_m", "q2_k": "q2_k",
        "7b_q4_k_m": "7b-instruct-q4_k_m"}  # tag -> keyword in the model file name (same convention as rag-quant)

ap = argparse.ArgumentParser()
ap.add_argument("tag", choices=TAGS)
ap.add_argument("--modes", default="none,retrieved")
ap.add_argument("--limit", type=int, default=0, help="only run the first N logs (for testing)")
args = ap.parse_args()

all_tests = json.load(open(ROOT / "eval/gold.json", encoding="utf-8"))
tests = all_tests[:args.limit] if args.limit else all_tests
events = {t["id"]: parse(open(ROOT / t["log"], encoding="utf-8").read()) for t in all_tests}

# 1. Frozen retrieval results: created on the first run, shared by all versions afterwards
ctx_path = ROOT / "eval/contexts_retrieved.json"
if ctx_path.exists():
    frozen = json.load(open(ctx_path, encoding="utf-8"))
else:
    frozen = {t["id"]: [h["case_id"] for h in retrieve(query_from_events(events[t["id"]]), k=3)] for t in all_tests}
    json.dump(frozen, open(ctx_path, "w", encoding="utf-8"), indent=1)
    print("Created frozen retrieval results:", ctx_path.name)

out_dir = ROOT / "outputs"
out_dir.mkdir(exist_ok=True)

for mode in args.modes.split(","):
    path = out_dir / f"{args.tag}__{mode}.jsonl"
    done = {json.loads(l)["qid"] for l in open(path, encoding="utf-8")} if path.exists() else set()
    todo = [t for t in tests if t["id"] not in done]
    print(f"[{args.tag}/{mode}] done {len(done)}, to run {len(todo)}")
    with open(path, "a", encoding="utf-8") as f:
        for i, t in enumerate(todo, 1):
            ids = frozen[t["id"]] if mode == "retrieved" else []
            r = generate(build_messages(events[t["id"]], [_cases[c] for c in ids] or None))
            if TAGS[args.tag] not in r["model"].lower():
                sys.exit(f"The server loaded {r['model']}, which does not match the requested {args.tag}; stopping.")
            rc, fix = parse_answer(r["answer"])
            rec = {"qid": t["id"], "mode": mode, "model_tag": args.tag, "context_ids": ids,
                   "answer": r["answer"], "pred_root_cause": rc, "pred_fix": fix, "finish": r["finish"],
                   "prompt_tokens": r["usage"]["prompt_tokens"], "gen_tokens": r["usage"]["completion_tokens"],
                   "prompt_ms": r["timings"].get("prompt_ms"), "predicted_ms": r["timings"].get("predicted_ms")}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
            ok = rc == t["root_cause"] and fix == t["team_fix"]
            print(f"  {i}/{len(todo)} {t['id']} {rc or '?':17} {fix or '?':26} {'OK' if ok else ''}", flush=True)
    rows = [json.loads(l) for l in open(path, encoding="utf-8")]
    gold = {t["id"]: t for t in all_tests}
    n = len(rows)
    print(f"== {args.tag}/{mode} summary ==  root cause {sum(r['pred_root_cause'] == gold[r['qid']]['root_cause'] for r in rows)}/{n}  "
          f"fix {sum(r['pred_fix'] == gold[r['qid']]['team_fix'] for r in rows)}/{n}  "
          f"truncated {sum(r['finish'] == 'length' for r in rows)}  "
          f"mean generated {statistics.mean(r['gen_tokens'] for r in rows):.0f} tokens")
