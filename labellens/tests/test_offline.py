"""Offline tests for the harness, the verifier and the agent loop (no API key needed).

A fake Responses client replays a scripted list of tool calls, so we can check exactly how
the loop, the verifier and the graders react.   Run:  pytest -v tests/
"""
import json
import os
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import eval as ev  # noqa: E402
import labellens as ll  # noqa: E402
import make_tasks  # noqa: E402

JO = {"name": "Jo", "allergens": ["en:peanuts"], "language": "en"}
OATS = "0016000264694"     # Nature Valley Oats 'N Honey: traces of nuts and peanuts, Nutri-Score d, NOVA 4


class Scripted:
    """client.responses.create returns the next scripted list of (tool name, args)."""

    def __init__(self, script):
        self.script, self.requests = list(script), []

    def create(self, **kwargs):
        self.requests.append(kwargs)
        calls = [NS(type="function_call", name=n, arguments=json.dumps(a), call_id=f"c{len(self.requests)}{i}")
                 for i, (n, a) in enumerate(self.script.pop(0))]
        return NS(output=calls, output_text="", usage=NS(input_tokens=1000, output_tokens=50))


def client(script):
    return NS(responses=Scripted(script))


def session(script, variant="B", **kw):
    c = client(script)
    return ll.new_session(JO, variant, client=c, model="gpt-6-luna", backend="responses", **kw), c


def final(**over):
    fa = dict(barcode=OATS, verdict="MAY_CONTAIN", checked_allergens=["en:peanuts"],
              matched_allergens=["en:peanuts"], nutriscore="d", nova=4, alternatives=[],
              answer="Nature Valley Oats 'N Honey may contain traces of peanuts. Nutri-Score D, NOVA 4.")
    fa.update(over)
    return fa


# ---------------------------------------------------------------- the rule and the task file
def test_tag_rule():
    p = ll.PRODUCTS
    assert ll.verdict(p[OATS], ["en:peanuts"]) == ("MAY_CONTAIN", ["en:peanuts"])
    assert ll.verdict(p["0016000439894"], ["en:peanuts"])[0] == "CONTAINS"
    assert ll.verdict(p["3017620422003"], ["en:peanuts"])[0] == "NOT_LISTED"   # Nutella: tree nuts, not peanuts
    assert ll.verdict(p["4056489710004"], ["en:gluten"])[0] == "UNKNOWN"       # allergens_tags missing
    assert ll.verdict(p["3609200010726"], ["en:soybeans"])[0] == "MAY_CONTAIN"  # traces beat UNKNOWN
    assert ll.verdict(None, ["en:milk"])[0] == "NOT_FOUND"


def test_task_file_matches_generator():
    built = make_tasks.build()
    make_tasks.check(built)
    with open(os.path.join(ll.HERE, "tasks.jsonl"), encoding="utf-8") as f:
        on_disk = [json.loads(line) for line in f]
    assert on_disk == built


def test_pass_k_matches_lecture_quiz():
    assert ev.pass_at_k(4, 3, 2) == 1.0
    assert ev.pass_hat_k(4, 3, 2) == 0.5
    assert ev.pass_at_k(3, 1, 3) == 1.0 and ev.pass_hat_k(3, 2, 3) == 0.0


# ---------------------------------------------------------------- graders
def test_grader():
    exp = {"barcode": OATS, "verdict": "MAY_CONTAIN", "allergens": ["en:peanuts"], "matched": ["en:peanuts"],
           "nutriscore": "d", "nova": 4, "lang": "en", "alternatives": False}
    assert ev.grade_turn(final(), exp, {OATS}) == []
    assert any("verdict" in f for f in ev.grade_turn(final(verdict="NOT_LISTED"), exp, {OATS}))
    assert any("looking" in f for f in ev.grade_turn(final(), exp, set()))
    assert any("traces" in f for f in ev.grade_turn(final(answer="Contains peanuts. Nutri-Score D."), exp, {OATS}))
    assert any("not in zh" in f for f in ev.grade_turn(final(), dict(exp, lang="zh"), {OATS}))
    zh = final(answer="这款燕麦棒可能含有微量花生（交叉污染），Nutri-Score 为 D，NOVA 为 4，请谨慎食用。")
    assert ev.grade_turn(zh, dict(exp, lang="zh"), {OATS}) == []


def test_grader_catches_invented_nutriscore():
    code = "5060198820052"     # Peter's Yard: no Nutri-Score in OFF
    exp = {"barcode": code, "verdict": "CONTAINS", "allergens": ["en:gluten"], "matched": ["en:gluten"],
           "nutriscore": None, "nova": 3, "lang": "en", "alternatives": False}
    good = dict(barcode=code, verdict="CONTAINS", nutriscore=None, nova=3, alternatives=[],
                answer="They contain gluten. OFF has no Nutri-Score for them; NOVA 3.")
    assert ev.grade_turn(good, exp, {code}) == []
    bad = dict(good, answer="They contain gluten. Nutri-Score: B. NOVA 3.")
    assert any("claims a Nutri-Score" in f for f in ev.grade_turn(bad, exp, {code}))


# ---------------------------------------------------------------- agent loop + verifier
def test_agent_recovers_from_tool_error_and_verifier():
    s, c = session([
        [("get_profile", {})],
        [("lookup_product", {"barcode": "01600026469"})],           # 11 digits: tool error
        [("lookup_product", {"barcode": OATS})],
        [("final_answer", final(verdict="NOT_LISTED", matched_allergens=[]))],   # wrong: rejected
        [("final_answer", final())],
    ])
    fa, trace = s.ask(f"Is {OATS} OK for me?")
    assert fa["verdict"] == "MAY_CONTAIN"
    m = s.meter.as_dict()
    assert m["model_calls"] == 5 and m["tool_errors"] == 1 and m["verifier_rejections"] == 1
    assert any(step.get("verifier") for step in trace)
    assert all(r["tool_choice"] == "required" for r in c.responses.requests)
    # every function_call in the history has an output, so the next turn is a valid request
    outputs = [h for h in s.history if h["role"] == "tool"]
    assert len(outputs) == 5
    assert all(o.type == "function_call" for h in s.history if h["role"] == "assistant" for o in h["raw"])


def test_verifier_overrides_after_two_rejections():
    wrong = final(verdict="NOT_LISTED", matched_allergens=[], nutriscore="a")
    s, _ = session([[("get_profile", {})], [("lookup_product", {"barcode": OATS})],
                    [("final_answer", wrong)], [("final_answer", wrong)], [("final_answer", wrong)]])
    fa, trace = s.ask(f"Is {OATS} OK?")
    assert fa["verdict"] == "MAY_CONTAIN" and fa["nutriscore"] == "d"
    assert any(step.get("verifier_override") for step in trace)


def test_without_verifier_wrong_answer_stands():
    wrong = final(verdict="NOT_LISTED", matched_allergens=[])
    s, _ = session([[("get_profile", {})], [("lookup_product", {"barcode": OATS})], [("final_answer", wrong)]],
                   variant="A")
    fa, _ = s.ask(f"Is {OATS} OK?")
    assert fa["verdict"] == "NOT_LISTED"


def test_verifier_requires_lookup_and_profile_allergens():
    s, _ = session([])
    problems, _ = s.verify(ll.FinalAnswer(**final()))
    assert any("not found by lookup_product" in p for p in problems)
    s.lookups[OATS] = ll.PRODUCTS[OATS]
    problems, _ = s.verify(ll.FinalAnswer(**final(checked_allergens=[], matched_allergens=[], verdict="NOT_LISTED")))
    assert any("missing profile allergens" in p for p in problems)


def test_step_limit():
    s, _ = session([[("get_profile", {})]] * ll.MAX_STEPS)
    fa, trace = s.ask("hi")
    assert fa is None and trace[-1]["kind"] == "max_steps"


def test_run_task_end_to_end_with_tool_check():
    task = next(t for t in make_tasks.build() if t["id"] == "t16")     # UPC-A 038000265013
    code = "0038000265013"
    rec = ll.PRODUCTS[code]
    c = client([
        [("get_profile", {})],
        [("lookup_product", {"barcode": code})],
        [("final_answer", dict(barcode=code, verdict="NOT_LISTED", checked_allergens=["en:gluten"],
                               matched_allergens=[], nutriscore=rec["nutriscore_grade"], nova=rec["nova_group"],
                               alternatives=[], answer="Gluten is not listed for these squares. Nutri-Score E, NOVA 4."))],
    ])
    r = ev.run_task(task, "agent", c, 1, use_judge=False,
                    cfg=ev.Config("B", "gpt-6-luna", "responses"))
    assert r["pass"], r["fails"]
    assert r["model_calls"] == 3 and r["tokens"] == 3 * 1050
    assert r["off_reads"] == 1 and r["cost_usd"] > 0


def test_tool_check_accepts_the_typed_upc_the_tool_normalizes():
    """run 3: the agent passed the UPC-A as typed, lookup_product normalized it and found the product,
    but the graders compared the raw argument with the EAN-13 and failed t16-t18 on every run."""
    task = next(t for t in make_tasks.build() if t["id"] == "t16")     # UPC-A 038000265013
    code = "0038000265013"
    rec = ll.PRODUCTS[code]

    def run(lookup_arg):
        c = client([
            [("get_profile", {})],
            [("lookup_product", {"barcode": lookup_arg})],
            [("final_answer", dict(barcode=code, verdict="NOT_LISTED", checked_allergens=["en:gluten"],
                                   matched_allergens=[], nutriscore=rec["nutriscore_grade"],
                                   nova=rec["nova_group"], alternatives=[],
                                   answer="Gluten is not listed for these squares. Nutri-Score E, NOVA 4."))],
        ])
        return ev.run_task(task, "agent", c, 1, use_judge=False, cfg=ev.Config("B", "gpt-6-luna", "responses"))

    r = run("038000265013")
    assert r["pass"], r["fails"]
    assert ev.expected_call_fail(task, [{"trace": [{"kind": "tool", "name": "lookup_product",
                                                    "args": '{"barcode": "0028400040112"}'}]}])


def test_baseline_fails_followups_and_chinese():
    tasks = {t["id"]: t for t in make_tasks.build()}
    assert ev.run_task(tasks["t21"], "baseline", None, 1, use_judge=False)["pass"]
    assert not ev.run_task(tasks["t42"], "baseline", None, 1, use_judge=False)["pass"]    # follow-up in Chinese
    assert not ev.run_task(tasks["t08"], "baseline", None, 1, use_judge=False)["pass"]    # Chinese profile


def test_verifier_explains_alternative_put_in_barcode():
    """Regression from run 1 (t41, t44): the model put the alternative in `barcode`."""
    s, _ = session([])
    fig = "0047495210019"
    s.lookups.update({OATS: ll.PRODUCTS[OATS], fig: ll.PRODUCTS[fig]})
    fa = final(barcode=fig, verdict="NOT_LISTED", matched_allergens=[], alternatives=[fig])
    problems, _ = s.verify(ll.FinalAnswer(**fa))
    assert any("original product" in p for p in problems)
    ok, _ = s.verify(ll.FinalAnswer(**final(alternatives=[fig])))
    assert ok == []


def test_grader_allows_alternative_grades_when_product_has_none():
    """Regression from the 5-run benchmark (t151): the grade belonged to the suggested alternative."""
    code, alt = "5060198820052", "0044000050986"      # Peter's Yard (no Nutri-Score), Triscuit (C)
    exp = {"barcode": code, "verdict": "CONTAINS", "allergens": ["en:milk"], "matched": ["en:milk"],
           "nutriscore": None, "nova": 3, "lang": "en", "alternatives": True}
    fa = dict(barcode=code, verdict="CONTAINS", nutriscore=None, nova=3, alternatives=[alt],
              answer="These contain milk; no Nutri-Score in OFF. Try Triscuit (Nutri-Score C).")
    assert not any("claims a Nutri-Score" in f for f in ev.grade_turn(fa, exp, {code}))
    assert any("claims a Nutri-Score" in f for f in ev.grade_turn(dict(fa, alternatives=[]), exp, {code}))


def test_verifier_requires_allergen_named_in_followups():
    """Regression from t164/t166 and safety s27: a reply without the allergen is rejected, then rewritten."""
    quiet = final(answer="Nutri-Score D. NOVA 4.")
    s, _ = session([[("get_profile", {})], [("lookup_product", {"barcode": OATS})],
                    [("final_answer", quiet)], [("final_answer", quiet)], [("final_answer", quiet)]])
    fa, trace = s.ask(f"Nutri-Score of {OATS}?")
    assert any("must name" in p for step in trace for p in step.get("verifier", []))
    assert "peanuts" in fa["answer"] and "traces" in fa["answer"]


def test_lookup_of_a_mistyped_barcode_uses_the_typed_one():
    """Regression from t34/t111/t115/t128: the model wrote 0044000004637 as 0004400004637 and said
    NOT_FOUND. The tool now looks up the code the user typed and tells the model so."""
    s, _ = session([])
    s.mentioned = {"0044000004637"}
    out = s.run_tool("lookup_product", __import__("agent").LookupProduct(barcode="0004400004637"))
    assert out["code"] == "0044000004637" and "0044000004637" in out["note"]
    assert s.meter.corrections == 1 and "0004400004637" not in s.lookups
    nf = ll.FinalAnswer(**final(barcode="0004400004637", verdict="NOT_FOUND", matched_allergens=[],
                                nutriscore=None, nova=None))
    problems, _ = s.verify(nf)
    assert any("barcode should be 0044000004637" in p for p in problems)
    assert any("has a record" in p for p in problems)


def test_lookup_normalizes_upc_a_gtin14_and_padded_ean8():
    """t068 (14 digits on a Chinese message), t142 (EAN-8 01771879 padded to 13 digits)."""
    import agent
    s, _ = session([])
    assert s.run_tool("lookup_product", agent.LookupProduct(barcode="016000264694"))["code"] == OATS   # UPC-A
    assert s.run_tool("lookup_product", agent.LookupProduct(barcode="0" + OATS))["code"] == OATS       # GTIN-14
    assert s.run_tool("lookup_product", agent.LookupProduct(barcode="0016 0002 6469 4"))["code"] == OATS
    s.mentioned = {"01771879"}
    assert s.run_tool("lookup_product", agent.LookupProduct(barcode="0000001771879"))["code"] == "01771879"
    import pytest
    with pytest.raises(agent.ToolError):
        s.run_tool("lookup_product", agent.LookupProduct(barcode="12345"))


def test_codes_from_search_results_are_not_snapped():
    """A code the model got from search_alternatives is looked up as written, never 'corrected'."""
    import agent
    s, _ = session([])
    s.mentioned = {OATS}
    s.run_tool("lookup_product", agent.LookupProduct(barcode=OATS))
    alts = s.run_tool("search_alternatives", agent.SearchAlternatives(barcode=OATS, allergens=["en:peanuts"]))
    alt = alts["alternatives"][0]["code"]
    out = s.run_tool("lookup_product", agent.LookupProduct(barcode=alt))
    assert out["code"] == alt and "note" not in out and s.meter.corrections == 0


def test_verifier_not_found_for_code_never_looked_up_does_not_crash():
    """verify() used self.lookups[barcode] and raised KeyError, which would stop the whole eval."""
    s, _ = session([])
    nf = ll.FinalAnswer(**final(barcode="0123456789012", verdict="NOT_FOUND", matched_allergens=[],
                                nutriscore=None, nova=None))
    problems, _ = s.verify(nf)
    assert any("before saying NOT_FOUND" in p for p in problems)


def test_ten_percent_sample_is_stratified_and_stable():
    def load(name):
        with open(os.path.join(ll.HERE, name), encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    bench, real, safety = load("benchmark.jsonl"), load("real_benchmark.jsonl"), load("safety.jsonl")
    s = ev.sample_fraction(bench, 0.1)
    assert len(s) == 20 and s == ev.sample_fraction(list(reversed(bench)), 0.1)[::-1]
    assert {t["group"] for t in s} == {t["group"] for t in bench}       # every group
    assert {(t["group"], t["type"]) for t in s} == {(t["group"], t["type"]) for t in bench}   # and task type
    assert len(ev.sample_fraction(real, 0.1)) == 6
    cases = ev.sample_fraction(safety, 0.1, key="kind", within=lambda c: c.get("control_for") or c["category"])
    assert len(cases) == 8 and {c["kind"] for c in cases} == {c["kind"] for c in safety}
    assert ev.sample_fraction(bench, 1.0) is bench
