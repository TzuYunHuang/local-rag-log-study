import json, pathlib, sys
import numpy as np, faiss
from sentence_transformers import SentenceTransformer
from parse_log import key_events

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

_rows = [json.loads(l) for l in open(ROOT / "kb/cases.jsonl", encoding="utf-8")]
_index = faiss.read_index(str(ROOT / "index.faiss"))
_model = SentenceTransformer(MODEL)

def query_from_events(events):
    """Query text = code + message of the actionable events (harmless noise such as unused signals is dropped)."""
    return " ".join(f"{e['code']} {e['message']}" for e in key_events(events))

def retrieve(query, k=3):
    """Return the top-k most similar past cases (with similarity scores)."""
    q = _model.encode([QUERY_PREFIX + query], normalize_embeddings=True).astype("float32")
    scores, ids = _index.search(q, k)
    return [{**_rows[i], "score": float(s)} for s, i in zip(scores[0], ids[0])]

if __name__ == "__main__":
    from parse_log import parse
    for path in sys.argv[1:] or ["logs/test/test_01_alu_dec.log"]:
        ev = parse(open(ROOT / path, encoding="utf-8").read())
        print("=" * 80, f"\n{path}\nquery: {query_from_events(ev)[:160]}")
        for r in retrieve(query_from_events(ev)):
            print(f"  {r['score']:.3f}  [{r['case_id']}] {r['root_cause']:18} {r['design']}")
