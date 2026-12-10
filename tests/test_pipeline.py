"""Unit tests that need no embedding model, index or llama-server.

    pytest tests/
"""
import json, pathlib, sys, types

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

# the heavy retrieve module is replaced by a stub before rag.py imports it
_stub = types.ModuleType("retrieve")
_stub.retrieve = lambda q, k=3: []
_stub.query_from_events = lambda ev: ""
sys.modules["retrieve"] = _stub

import parse_log, rag  # noqa: E402

def test_parse_latch_log():
    ev = parse_log.parse((ROOT / "logs/test/test_01_alu_dec.log").read_text())
    codes = {e["code"] for e in ev}
    assert {"LATCH", "CASEINCOMPLETE"} <= codes

def test_noise_is_dropped_from_query_events():
    ev = parse_log.parse((ROOT / "logs/test/test_07_top_core.log").read_text())
    assert "UNUSEDSIGNAL" in {e["code"] for e in ev}
    assert "UNUSEDSIGNAL" not in {e["code"] for e in parse_log.key_events(ev)}

def test_missing_module_is_parsed_as_an_error():
    ev = parse_log.parse((ROOT / "logs/test/test_03_dma_ctrl.log").read_text())
    assert [e["code"] for e in ev] == ["MODMISSING"]
    assert ev[0]["severity"] == "error" and "crc_unit" in ev[0]["message"]

def test_only_verilator_events_and_no_local_paths_in_logs():
    for p in list((ROOT / "logs/test").glob("*.log")) + list((ROOT / "logs/kb").glob("*.log")):
        text = p.read_text()
        assert "yosys" not in text.lower() and "working directory" not in text
        assert {e["tool"] for e in parse_log.parse(text)} == {"verilator"}

def test_every_test_class_has_its_own_verilator_code():
    """Every gold root cause must be visible in the log (no class that only another tool would show)."""
    expected = {"latch_inferred": "LATCH", "undefined_module": "MODMISSING", "width_mismatch": "WIDTHTRUNC",
                "port_mismatch": "PINMISSING", "comb_loop": "UNOPTFLAT"}
    for g in json.load(open(ROOT / "eval/gold.json")):
        codes = {e["code"] for e in parse_log.parse((ROOT / g["log"]).read_text())}
        assert expected[g["root_cause"]] in codes, g["id"]

def test_every_test_log_has_gold_and_valid_labels():
    gold = json.load(open(ROOT / "eval/gold.json")); labels = json.load(open(ROOT / "eval/labels.json"))
    assert len(gold) == 10
    for g in gold:
        assert g["root_cause"] in labels["root_causes"]
        assert g["team_fix"] in labels["fix_options"][g["root_cause"]]

def test_test_designs_not_in_knowledge_base():
    gold = {g["design"] for g in json.load(open(ROOT / "eval/gold.json"))}
    kb = {json.loads(l)["design"] for l in open(ROOT / "kb/cases.jsonl")}
    assert not gold & kb

def test_prompt_has_cases_only_in_retrieved_mode():
    ev = [{"tool": "verilator", "code": "LATCH", "message": "m"}]
    case = {"case_id": "K01", "root_cause": "latch_inferred", "symptom": "s", "what_happened": "w",
            "team_fix": "default_at_top", "team_fix_text": "t"}
    none = rag.build_messages(ev)[1]["content"]
    ret = rag.build_messages(ev, [case])[1]["content"]
    assert "Similar past cases" not in none and "K01" not in none
    assert "Similar past cases" in ret and "default_at_top" in ret

def test_parse_answer_variants():
    assert rag.parse_answer('{"root_cause": "latch_inferred", "fix": "default_at_top"}') == ("latch_inferred", "default_at_top")
    assert rag.parse_answer('Sure: ```json\n{"root_cause":"comb_loop","fix":"break_with_register"}\n```') == ("comb_loop", "break_with_register")
    assert rag.parse_answer("it is a comb_loop, use break_with_register") == ("comb_loop", "break_with_register")
    assert rag.parse_answer("no idea") == ("", "")
