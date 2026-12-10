"""Diagnosis agent: a fixed sequence of tool calls, then one LLM call, with a trace of every step.

    parse_log -> search_cases -> LLM (events + retrieved cases) -> {"root_cause", "fix"}

The tool sequence is decided by code, not by the model: in the try_tools.py experiment the model
chose to call the retrieval tool in only 5 of 10 logs and got 4/10 right, the same as no retrieval
(it often queried the harmless UNUSEDSIGNAL warning). The model does what it is good at: reading the
events plus the retrieved cases and writing the answer.
"""
import time

import rag
import tools


def _step(trace, name, args, summary, t0):
    trace.append({"name": name, "args": args, "summary": summary, "ms": int((time.perf_counter() - t0) * 1000)})


def diagnose(log: str, k: int = 3, generate=None) -> dict:
    """Run the agent on one raw log. `generate(messages)` defaults to rag.generate (llama-server)."""
    generate = generate or rag.generate
    trace = []

    t0 = time.perf_counter()
    parsed = tools.parse_log(log)
    events = parsed["events"]
    if not events:
        raise ValueError("no Verilator warning or error lines found")
    _step(trace, "parse_log", {"chars": len(log)},
          f"{len(events)} events; query: {parsed['query']}", t0)

    t0 = time.perf_counter()
    hits = tools.search_cases(parsed["query"], k=k)
    _step(trace, "search_cases", {"query": parsed["query"], "k": k},
          "top-%d: %s" % (len(hits), ", ".join(h["case_id"] for h in hits)), t0)

    t0 = time.perf_counter()
    out = generate(rag.build_messages(events, hits))
    root_cause, fix = rag.parse_answer(out["answer"])
    _step(trace, "llm", {"prompt_tokens": out["usage"]["prompt_tokens"]},
          f"root_cause={root_cause or '-'} fix={fix or '-'}", t0)

    return {"events": events, "query": parsed["query"], "retrieved": hits, "trace": trace,
            "root_cause": root_cause, "fix": fix, "answer": out["answer"], "finish": out["finish"],
            "model": out.get("model", ""), "usage": out["usage"]}
