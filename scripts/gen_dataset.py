"""Builds designs/, logs/, kb/cases.jsonl, gold.json from designs.py using real Verilator runs."""
import os, subprocess, json, shutil, re
from designs import *
from parse_log import parse, key_events

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # repo root
VERILATOR = shutil.which("verilator") or "verilator-cli"

def run_tools(vfile, top):
    cwd, base = os.path.dirname(vfile), os.path.basename(vfile)   # relative path keeps logs short
    v = subprocess.run([VERILATOR, "--lint-only", "-Wall", "-Wno-DECLFILENAME", "--top-module", top, base],
                       capture_output=True, text=True, cwd=cwd)
    # drop tool chatter and the line that prints the machine's working directory
    vtxt = "\n".join(l for l in (v.stdout + v.stderr).splitlines()
                     if not l.startswith("- ") and "With current working directory" not in l).strip()
    return f"===== verilator --lint-only -Wall =====\n{vtxt}\n"

def main():
    for d in ("designs/test", "designs/kb", "logs/test", "logs/kb", "kb", "eval"):
        os.makedirs(os.path.join(HERE, d), exist_ok=True)
    gold, cases = [], []
    for i, (name, cls, src) in enumerate(TEST, 1):
        p = os.path.join(HERE, "designs/test", f"{name}.v"); open(p, "w").write(src)
        log = run_tools(p, name); lp = os.path.join(HERE, "logs/test", f"test_{i:02d}_{name}.log"); open(lp, "w").write(log)
        gold.append({"id": f"test_{i:02d}", "design": name, "log": os.path.relpath(lp, HERE),
                     "root_cause": cls, "team_fix": TEAM_FIX[cls]})
    for i, (name, cls, src, note) in enumerate(KB, 1):
        p = os.path.join(HERE, "designs/kb", f"{name}.v"); open(p, "w").write(src)
        log = run_tools(p, name); open(os.path.join(HERE, "logs/kb", f"{name}.log"), "w").write(log)
        ev = key_events(parse(log))
        symptom = "; ".join(f"{e['code']}: {e['message']}" for e in ev) or "(no actionable events)"
        cases.append({"case_id": f"K{i:02d}", "design": name, "root_cause": cls, "symptom": symptom[:600],
                      "what_happened": note, "team_fix": TEAM_FIX[cls], "team_fix_text": TEAM_REASON[cls]})
    json.dump(gold, open(os.path.join(HERE, "eval/gold.json"), "w"), indent=2)
    with open(os.path.join(HERE, "kb/cases.jsonl"), "w") as f:
        for c in cases: f.write(json.dumps(c) + "\n")
    json.dump({"root_causes": ROOT_CAUSES, "fix_options": FIX_OPTIONS},
              open(os.path.join(HERE, "eval/labels.json"), "w"), indent=2)
    print(len(gold), "test logs,", len(cases), "KB cases")

if __name__ == "__main__":
    main()
