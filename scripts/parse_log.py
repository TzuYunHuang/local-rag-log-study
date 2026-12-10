"""Raw Verilator lint log -> list of structured events (JSON)."""
import re, json, sys

VER = re.compile(r"^%(Warning|Error)(?:-(\w+))?: (\S+?):(\d+):(\d+): (.*)$")
NOISE = {"UNUSEDSIGNAL", "UNUSEDPARAM", "DECLFILENAME"}

def parse(text):
    events = []
    for line in text.splitlines():
        m = VER.match(line)
        if m:
            sev, code, f, ln, col, msg = m.groups()
            events.append({"tool": "verilator", "severity": sev.lower(), "code": code or "ERROR",
                           "file": f, "line": int(ln), "message": msg.strip()})
    return events

def key_events(events):
    """Events worth querying on (drops harmless noise)."""
    keep = [e for e in events if e["code"] not in NOISE]
    return keep or events

if __name__ == "__main__":
    print(json.dumps(parse(open(sys.argv[1]).read()), indent=2))
