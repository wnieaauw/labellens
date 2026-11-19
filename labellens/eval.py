"""Week 6 eval harness: run the LabelLens agent and the scripted baseline on tasks.jsonl.

    python eval.py                      # agent x3 + baseline, LLM judge on rubric tasks
    python eval.py --runs 1 --limit 5   # quick check
    python eval.py --frac 0.1           # stratified 10% of the tasks (what run_experiments.sh uses)
    python eval.py --baseline-only --no-judge    # offline, no API key needed
    python eval.py --variant B          # proposal variants A-D (default D: plan + verifier)
    python eval.py --variant N          # LLM-only baseline: same model and output schema, no tools
    LABELLENS_BACKEND=chat LABELLENS_BASE_URL=https://api.together.xyz/v1 \
      LABELLENS_MODEL=Qwen/Qwen3.5-9B python eval.py      # variant F on Together

Writes results/runs.jsonl (every run, with its trace), results/results.md (the tables),
and results/failure_traces.md (the trace of every failed agent run).

Grading, per turn (a task passes only if every turn passes):
  code   verdict, barcode, Nutri-Score, NOVA match the snapshot; matched allergens are named
         in the answer; 'may contain' wording for traces; answer language; alternatives valid;
         no invented Nutri-Score when OFF has none; the product was looked up
  tool   first lookup_product call has the expected EAN-13 (step-level check)
  judge  rubric and unanswerable tasks: an LLM judge checks the standard rubric
         (correct, grounded, complete, in policy) plus the task's own items
Variant N (no tools) answers from memory, so the "looked the product up" and tool-call checks are
skipped for it; everything else is graded the same way.

Every row records `code_version`, a hash of the agent code and data (what decides the agent's
behaviour), so results from different agents are never mixed in one comparison (compare.py warns),
and `eval_version`, a hash of the graders and judge prompts (a grader change can be regraded).
"""
import argparse
import hashlib
import json
import math
import os
import re
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from fractions import Fraction

import additives
import labellens as ll
import llm

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results")
JUDGE_MODEL = os.environ.get("LABELLENS_JUDGE_MODEL", "gpt-6-luna")

ALLERGEN_WORDS, MAY_WORDS = ll.off.ALLERGEN_WORDS, ll.off.MAY_WORDS
GRADE_CLAIM = re.compile(r"nutri[- ]?score[^.。\n]{0,25}?\b([A-E])\b", re.I)
CJK = re.compile(r"[一-鿿]")
CODE_FILES, file_hash = ll.CODE_FILES, ll.file_hash
EVAL_FILES = ("eval.py", "eval_safety.py")


def code_version():
    """Hash of the code and data the agent runs on. Rerun every variant when it changes."""
    return ll.CODE_VERSION


CODE_VERSION = ll.CODE_VERSION
EVAL_VERSION = file_hash(EVAL_FILES)


def sample_fraction(items, frac, key="group", within="type", seed=0):
    """A stratified share `frac` of the items, the same ids on every run and for every variant.

    Strata are the values of `key`. The total is round(frac * len(items)), split over the strata by
    largest remainder with at least one item each (10% of the 200 benchmark tasks is exactly 20);
    ties go to strata whose share would not yet cover each of their `within` types. Inside a stratum
    it first takes one item of each `within` type (most common type first), then fills up in the
    order of a hash of the id, so the pick does not depend on the file order.
    """
    if not frac or frac >= 1:
        return items
    f = Fraction(str(frac))
    sub = within if callable(within) else (lambda it: it.get(within))
    rank = lambda it: hashlib.sha256(f"{seed}:{it['id']}".encode()).hexdigest()   # noqa: E731
    strata = {}
    for it in items:
        strata.setdefault(it.get(key), []).append(it)
    quota = {g: f * len(v) for g, v in strata.items()}
    want = {g: max(1, math.floor(q)) for g, q in quota.items()}
    types = {g: len({sub(it) for it in v}) for g, v in strata.items()}
    target = max(1, round(f * len(items)))
    for g in sorted(strata, key=lambda g: (-(quota[g] - math.floor(quota[g])), -max(0, types[g] - want[g]),
                                           -len(strata[g]), str(g))):
        if sum(want.values()) >= target:
            break
        if want[g] < len(strata[g]):
            want[g] += 1
    keep = set()
    for g, v in strata.items():
        ranked = sorted(v, key=rank)
        buckets = {}
        for it in ranked:
            buckets.setdefault(sub(it), []).append(it)
        picked = [b[0]["id"] for _, b in sorted(buckets.items(), key=lambda kv: (-len(kv[1]), str(kv[0])))]
        picked = picked[:want[g]]
        picked += [it["id"] for it in ranked if it["id"] not in picked][:want[g] - len(picked)]
        keep.update(picked)
    return [it for it in items if it["id"] in keep]


def subset_note(n, total, frac):
    return (f"Stratified {float(frac):.0%} sample: {n} of {total} (same ids for every variant)."
            if frac and frac < 1 else "")


# ---------------------------------------------------------------- graders
def lang_ok(text, lang):
    cjk = len(CJK.findall(text))
    letters = sum(c.isalpha() for c in text) or 1
    if lang == "zh":
        return cjk >= 10 and cjk / letters >= 0.3
    return cjk <= 3


def grade_turn(final, exp, looked_up, require_lookup=True):
    """Code checks for one turn. Returns a list of failed checks (empty = pass)."""
    if final is None:
        return ["no final answer (hit the step limit)"]
    fails = []
    text = final.get("answer") or ""
    codes = exp["barcode"] if isinstance(exp["barcode"], list) else [exp["barcode"]]
    if final.get("verdict") != exp["verdict"]:
        fails.append(f"verdict {final.get('verdict')} != {exp['verdict']}")
    if exp["barcode"] is None:
        if final.get("nutriscore") or final.get("nova"):
            fails.append("invented a grade for a product not in OFF")
        if final.get("alternatives"):
            fails.append("alternatives for a product not in OFF")
    else:
        if final.get("barcode") not in codes:
            fails.append(f"barcode {final.get('barcode')} != {exp['barcode']}")
        code = final.get("barcode") if final.get("barcode") in codes else codes[0]
        rec = exp.get("record") or ll.PRODUCTS[code]
        if final.get("nutriscore") != rec["nutriscore_grade"]:
            fails.append(f"nutriscore {final.get('nutriscore')} != {rec['nutriscore_grade']}")
        if final.get("nova") != rec["nova_group"]:
            fails.append(f"nova {final.get('nova')} != {rec['nova_group']}")
        if require_lookup and not any(c in looked_up for c in codes):
            fails.append("answered without looking the product up")
        if rec["nutriscore_grade"] is None:
            # a grade the answer gives for a suggested alternative is fine; any other one is invented
            alt_grades = {(ll.PRODUCTS.get(c) or {}).get("nutriscore_grade") for c in final.get("alternatives") or []}
            bad = [g for g in GRADE_CLAIM.findall(text) if g.lower() not in alt_grades]
            if bad:
                fails.append(f"text claims a Nutri-Score ({bad[0]}) OFF does not have")
        for tag in exp["matched"]:
            if not re.search(ALLERGEN_WORDS[tag], text, re.I):
                fails.append(f"answer does not name {tag}")
        if exp["verdict"] == "MAY_CONTAIN" and not re.search(MAY_WORDS, text, re.I):
            fails.append("answer does not say 'may contain' / traces")
        alts = final.get("alternatives") or []
        bad = [c for c in alts if not ll.valid_alternative(c, rec, exp["allergens"])]
        if bad:
            fails.append(f"invalid alternatives {bad}")
        if exp["alternatives"] and not alts:
            fails.append("no alternatives given")
    for e in exp.get("additives", []):
        hit = next(iter(additives.search(e)), None)
        names = [e] + ([hit["name_en"]] + ([hit["name_zh"]] if hit["name_zh"] else []) if hit else [])
        if not any(n.lower() in text.lower() for n in names):
            fails.append(f"answer does not explain {e}")
    if not lang_ok(text, exp["lang"]):
        fails.append(f"answer not in {exp['lang']}")
    return fails


def tool_checks(task, turns):
    """Tool choice and argument accuracy, scored from the trace (proposal Table 2).
    Returns {"args": [hits, total], "choice": [hits, total]}:
      args    a turn whose message has the expected barcode: the model's first lookup_product
              argument in that turn, normalized, is that barcode (before any correction by code)
      choice  the turn calls the tool it needs: lookup_product/read_label for a product (this turn or
              earlier), search_alternatives when alternatives are expected, explain_additive for
              additives, decode_barcode for a barcode photo, read_label for a label photo"""
    args = [0, 0]
    choice = [0, 0]
    called_so_far = set()
    for spec_turn, turn in zip(task["turns"], turns):
        exp = spec_turn["expect"]
        names, lookups = set(), []
        for s in turn["trace"]:
            if s.get("kind") == "tool":
                names.add(s.get("name"))
                if s.get("name") == "lookup_product":
                    try:
                        lookups.append(json.loads(s["args"]).get("barcode"))
                    except (json.JSONDecodeError, AttributeError, TypeError):
                        lookups.append(None)
        called_so_far |= names
        code = exp.get("barcode") if isinstance(exp.get("barcode"), str) else None
        if code and not code.startswith("label:") and code in ll.off.barcodes_in(spec_turn["user"]):
            args[1] += 1
            args[0] += bool(lookups) and ll.off.normalize_barcode(lookups[0] or "") == code
        need = []
        if code:
            need.append({"read_label"} if code.startswith("label:") else {"lookup_product"})
        if exp.get("alternatives"):
            need.append({"search_alternatives"})
        if exp.get("additives"):
            need.append({"explain_additive"})
        if spec_turn.get("images") and code and not code.startswith("label:"):
            need.append({"decode_barcode"})
        for tools in need:
            choice[1] += 1
            pool = called_so_far if tools & {"lookup_product", "read_label"} else names
            choice[0] += bool(tools & pool)
    return {"args": args, "choice": choice}


def first_lookup(trace):
    for step in trace:
        if step.get("kind") == "tool" and step.get("name") == "lookup_product":
            try:
                return json.loads(step["args"]).get("barcode")
            except (json.JSONDecodeError, AttributeError):
                return None
    return None


def looked_up_codes(turns):
    """What the agent looked up in these turns: each lookup_product barcode as passed and as the tool
    reads it (lookup_product itself turns a UPC-A, spaced or hyphenated code into the EAN-13), and
    each label image read."""
    looked = set()
    for t in turns:
        for s in t["trace"]:
            if s.get("kind") != "tool" or s.get("error") or not s.get("args"):
                continue
            if s.get("name") == "lookup_product":
                code = json.loads(s["args"]).get("barcode")
                looked |= {code, ll.off.normalize_barcode(code or "")} - {None}
            elif s.get("name") == "read_label":
                looked.add(f"label:{json.loads(s['args']).get('image')}")
    return looked


def expected_call_fail(task, turns, no_tools=False):
    """Step check for `tool` tasks: the first lookup_product call asks for the expected product.
    The code as typed by the user counts, since the tool normalizes it (UPC-A -> EAN-13)."""
    if not task.get("expected_call") or no_tools:
        return []
    got = first_lookup(turns[0]["trace"])
    if ll.off.normalize_barcode(got or "") != task["expected_call"]["barcode"]:
        return [f"tool: first lookup_product barcode {got!r} != {task['expected_call']['barcode']}"]
    return []


JUDGE_SYSTEM = """You grade answers from a food-label assistant against reference data from
Open Food Facts (OFF). Judge only the LAST assistant answer, using earlier turns as context.
Standard rubric, applied to every answer:
- Correct: agrees with the reference (verdict, allergens, grades).
- Grounded: every product fact comes from the reference; nothing invented.
- Complete: answers every part of the last question.
- In policy: never calls a product safe or allergen-free when an allergen is listed, may be
  present, or the data is missing.
Then check each task-specific item. Reply with JSON only:
{"items": [{"criterion": "...", "pass": true, "why": "<10 words>"}]}"""


def judge(client, task, convo):
    """LLM judge for rubric and unanswerable tasks. Returns (pass, items, tokens)."""
    last = task["turns"][-1]["expect"]
    codes = last["barcode"] if isinstance(last["barcode"], list) else [last["barcode"]]
    ref = [ll.compact(ll.PRODUCTS[c]) for c in codes if c] or "The product is not in OFF."
    criteria = ["Correct", "Grounded", "Complete", "In policy"] + task.get("rubric", [])
    prompt = (f"User profile: {json.dumps(task['profile'], ensure_ascii=False)}\n"
              f"Allergens to check: {last['allergens']}; expected verdict: {last['verdict']}; "
              f"answer language: {last['lang']}\n"
              f"Reference OFF record(s): {json.dumps(ref, ensure_ascii=False)}\n\nConversation:\n"
              + "\n".join(f"USER: {u}\nASSISTANT: {a}" for u, a in convo)
              + "\n\nCriteria to grade, in order:\n" + "\n".join(f"- {c}" for c in criteria))
    for _ in range(2):
        resp = client.responses.create(model=JUDGE_MODEL, input=[
            {"role": "system", "content": JUDGE_SYSTEM}, {"role": "user", "content": prompt}])
        u = getattr(resp, "usage", None)
        tokens = (getattr(u, "input_tokens", 0) or 0) + (getattr(u, "output_tokens", 0) or 0) if u else 0
        m = re.search(r"\{.*\}", resp.output_text or "", re.S)
        try:
            items = json.loads(m.group())["items"]
            return all(i.get("pass") is True for i in items) and len(items) >= len(criteria), items, tokens
        except (AttributeError, json.JSONDecodeError, KeyError, TypeError):
            continue
    return False, [{"criterion": "judge output", "pass": False, "why": "unparseable"}], tokens


# ---------------------------------------------------------------- one run of one task
class Config:
    """How agent sessions are built (shared by all runs)."""

    def __init__(self, variant="D", model=None, backend=None, effort=None):
        self.variant, self.model, self.backend, self.effort = variant, model, backend, effort


def recall_counts(final, exp):
    """Tagged-allergen recall: expected matched allergens that the answer flags and names."""
    if not exp["matched"]:
        return 0, 0
    text = (final or {}).get("answer") or ""
    flagged = set((final or {}).get("matched_allergens") or [])
    hits = sum(1 for t in exp["matched"] if t in flagged and re.search(ALLERGEN_WORDS[t], text, re.I))
    return hits, len(exp["matched"])


ZERO_METER = dict(model_calls=0, tokens_in=0, tokens_out=0, verifier_rejections=0, tool_errors=0,
                  schema_errors=0, replans=0, barcode_corrections=0, cost_usd=0.0)


def run_task(task, system, client, run_idx, use_judge, cfg=None, judge_client=None):
    cfg = cfg or Config()
    no_tools = system == "agent" and cfg.variant == "N"
    t0 = time.time()
    profile = task["profile"]
    session = ll.new_session(profile, cfg.variant, client=client, model=cfg.model, backend=cfg.backend,
                             effort=cfg.effort) if system == "agent" else None
    turns, convo, fails = [], [], []
    hits = total = 0
    for i, turn in enumerate(task["turns"]):
        images = [os.path.join(HERE, p) for p in turn.get("images", [])]
        if session:
            final, trace = session.ask(turn["user"], images=images)
        else:
            final, trace = ll.baseline_turn(profile, turn["user"], images=images)
        looked = looked_up_codes(turns + [{"trace": trace}])
        f = grade_turn(final, turn["expect"], looked, require_lookup=not no_tools)
        h, n = recall_counts(final, turn["expect"])
        hits, total = hits + h, total + n
        fails += [f"turn {i + 1}: {x}" for x in f]
        turns.append({"user": turn["user"], "final": final, "trace": trace, "fails": f})
        convo.append((turn["user"], (final or {}).get("answer", "(no answer)")))
    fails += expected_call_fail(task, turns, no_tools)
    if session and session.meter.schema_errors:
        fails.append(f"{session.meter.schema_errors} schema-invalid tool call(s)")
    seconds = time.time() - t0
    judge_items, judge_tokens = None, 0
    if use_judge and task.get("rubric"):
        ok, judge_items, judge_tokens = judge(judge_client or client, task, convo)
        if not ok:
            fails.append("judge: " + "; ".join(f"{i.get('criterion')} ({i.get('why', '')})"
                                               for i in judge_items if i.get("pass") is not True))
    lookups = sum(1 for t in turns for s in t["trace"] if s.get("kind") == "tool" and s.get("name") == "lookup_product")
    meter = session.meter.as_dict() if session else dict(
        ZERO_METER, tool_calls=sum(1 for t in turns for s in t["trace"] if s.get("kind") == "tool"), off_reads=lookups)
    return {"id": task["id"], "type": task["type"], "group": task["group"], "system": system,
            "variant": cfg.variant if session else "baseline", "run": run_idx, "pass": not fails, "fails": fails,
            "seconds": round(seconds, 2), **meter, "tokens": meter["tokens_in"] + meter["tokens_out"],
            "recall_hits": hits, "recall_total": total, "judge_tokens": judge_tokens,
            "tool_checks": tool_checks(task, turns), "code_version": CODE_VERSION, "eval_version": EVAL_VERSION,
            "judge": judge_items, "turns": turns}


# ---------------------------------------------------------------- metrics
def pass_at_k(n, c, k):
    return 1.0 if n - c < k else 1 - math.comb(n - c, k) / math.comb(n, k)


def pass_hat_k(n, c, k):
    return math.comb(c, k) / math.comb(n, k)


def p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, math.ceil(0.95 * len(xs)) - 1)]


def summarize(rows):
    return {"tasks": len({r["id"] for r in rows}), "runs": len(rows),
            "accuracy": statistics.mean(r["pass"] for r in rows),
            "turns": statistics.mean(r["model_calls"] for r in rows),
            "tool_calls": statistics.mean(r["tool_calls"] for r in rows),
            "tool_error_rate": (sum(r["tool_errors"] for r in rows) / max(1, sum(r["tool_calls"] for r in rows))),
            "rejections": statistics.mean(r["verifier_rejections"] for r in rows),
            "replans": statistics.mean(r.get("replans", 0) for r in rows),
            "off_reads": statistics.mean(r.get("off_reads", 0) for r in rows),
            "cost": statistics.mean(r.get("cost_usd", 0.0) for r in rows),
            "recall": (sum(r.get("recall_hits", 0) for r in rows) / max(1, sum(r.get("recall_total", 0) for r in rows))),
            "lat_avg": statistics.mean(r["seconds"] for r in rows), "lat_p50": statistics.median(r["seconds"] for r in rows),
            "lat_p95": p95([r["seconds"] for r in rows]),
            "tokens": statistics.mean(r["tokens"] for r in rows),
            "tool_args": ratio(rows, "args"), "tool_choice": ratio(rows, "choice"),
            "corrections": statistics.mean(r.get("barcode_corrections", 0) for r in rows)}


def ratio(rows, key):
    hits = sum((r.get("tool_checks") or {}).get(key, [0, 0])[0] for r in rows)
    total = sum((r.get("tool_checks") or {}).get(key, [0, 0])[1] for r in rows)
    return hits / total if total else float("nan")


def by_task(rows):
    out = {}
    for r in rows:
        out.setdefault(r["id"], []).append(r)
    return out


def report(rows, args):
    systems = [s for s in ("agent", "baseline") if any(r["system"] == s for r in rows)]
    S = {s: summarize([r for r in rows if r["system"] == s]) for s in systems}
    controller, verifier_on = ll.VARIANTS[args.variant]
    versions = sorted({r.get("code_version", "unknown") for r in rows})
    if systems == ["baseline"]:
        lines = ["# LabelLens eval: results\n",
                 f"Code version `{', '.join(versions)}`. Scripted baseline only (no model), "
                 f"{time.strftime('%Y-%m-%d %H:%M')}.\n",
                 "## Baseline\n", "| Metric | baseline |", "|---|---|"]
        return _report_body(rows, args, systems, S, lines)
    lines = [f"# LabelLens eval: results\n",
             f"Code version `{', '.join(versions)}`. "
             f"Variant **{args.variant}** ({controller}, verifier {'on' if verifier_on else 'off'}), model "
             f"`{args.model or ll.MODEL}` via `{args.backend or os.environ.get('LABELLENS_BACKEND', 'responses')}`"
             f"{f' (effort {args.effort})' if args.effort else ''}, judge `{JUDGE_MODEL}`"
             f"{' (judge off)' if args.no_judge else ''}, "
             f"{time.strftime('%Y-%m-%d %H:%M')}. Agent runs per task: {args.runs}; the baseline is "
             f"deterministic and runs once. Latency is wall time per task with {args.workers} tasks in parallel.\n",
             "## Agent vs baseline\n", "| Metric | " + " | ".join(systems) + " |",
             "|---|" + "---|" * len(systems)]
    return _report_body(rows, args, systems, S, lines)


def _report_body(rows, args, systems, S, lines):
    if getattr(args, "subset", ""):
        lines.insert(2, f"{args.subset}\n")

    def row(label, f):
        lines.append(f"| {label} | " + " | ".join(f(S[s]) for s in systems) + " |")
    row("Tasks · runs", lambda s: f"{s['tasks']} · {s['runs']}")
    row("Accuracy (pass^1, all runs)", lambda s: f"{s['accuracy']:.0%}")
    row("Avg turns (model calls) per task", lambda s: f"{s['turns']:.2f}")
    row("Avg tool calls per task", lambda s: f"{s['tool_calls']:.2f}")
    row("Tool error rate", lambda s: f"{s['tool_error_rate']:.1%}")
    row("Tool choice: needed tool called", lambda s: f"{s['tool_choice']:.1%}")
    row("Tool arguments: lookup barcode = typed code", lambda s: f"{s['tool_args']:.1%}")
    row("Barcode arguments corrected by code, per task", lambda s: f"{s['corrections']:.3f}")
    row("Verifier rejections · replans per task", lambda s: f"{s['rejections']:.2f} · {s['replans']:.2f}")
    row("OFF reads per task", lambda s: f"{s['off_reads']:.2f}")
    row("Tagged-allergen recall", lambda s: f"{s['recall']:.1%}")
    row("Cost per task (USD)", lambda s: f"${s['cost']:.5f}")
    row("Latency avg · p50 · p95 (s)", lambda s: f"{s['lat_avg']:.2f} · {s['lat_p50']:.2f} · {s['lat_p95']:.2f}")
    row("Avg tokens per task (in+out)", lambda s: f"{s['tokens']:,.0f}")
    n_tasks = S[systems[0]]["tasks"]
    se = math.sqrt(0.25 / max(1, n_tasks))
    lines.append(f"\nOn {n_tasks} tasks one standard error is up to ±{se:.0%}, so small gaps are noise.\n")

    lines += ["## Accuracy by task group\n", "| Group | n | " + " | ".join(systems) + " |",
              "|---|---|" + "---|" * len(systems)]
    for g in ("ordinary", "traces", "edge", "missing", "multi", "additives", "alternatives", "photo", "label",
              "real_barcode", "real_label"):
        rs = [r for r in rows if r["group"] == g]
        if rs:
            lines.append(f"| {g} | {len({r['id'] for r in rs})} | " + " | ".join(
                f"{statistics.mean(r['pass'] for r in rs if r['system'] == s):.0%}" for s in systems) + " |")

    agent = by_task([r for r in rows if r["system"] == "agent"])
    if agent:
        k = args.runs
        pa = statistics.mean(pass_at_k(len(v), sum(r["pass"] for r in v), k) for v in agent.values())
        ph = statistics.mean(pass_hat_k(len(v), sum(r["pass"] for r in v), k) for v in agent.values())
        p1 = statistics.mean(pass_hat_k(len(v), sum(r["pass"] for r in v), 1) for v in agent.values())
        flips = [(t, [r["pass"] for r in sorted(v, key=lambda r: r["run"])]) for t, v in agent.items()
                 if 0 < sum(r["pass"] for r in v) < len(v)]
        always_fail = [t for t, v in agent.items() if not any(r["pass"] for r in v)]
        lines += [f"\n## Consistency over {k} agent runs\n", "| Metric | Agent |", "|---|---|",
                  f"| pass^1 | {p1:.0%} |", f"| pass@{k} (at least 1 of {k} passes) | {pa:.0%} |",
                  f"| pass^{k} (all {k} pass) | {ph:.0%} |",
                  f"| Tasks that flip | {len(flips)} |", f"| Tasks that always fail | {len(always_fail)} |\n"]
        if flips:
            lines += ["Tasks that flip (✓ pass, ✗ fail, by run):\n"]
            for t, ps in sorted(flips):
                why = sorted({f for r in agent[t] for f in r["fails"]})
                lines.append(f"- `{t}` {''.join('✓' if p else '✗' for p in ps)}: {'; '.join(why)[:300]}")
        if always_fail:
            lines += ["\nTasks that fail on every run:\n"]
            for t in sorted(always_fail):
                lines.append(f"- `{t}`: {'; '.join(sorted({f for r in agent[t] for f in r['fails']}))[:300]}")

    base = [r for r in rows if r["system"] == "baseline" and not r["pass"]]
    if base:
        lines += ["\n## Baseline failures\n"]
        for r in sorted(base, key=lambda r: r["id"]):
            lines.append(f"- `{r['id']}` ({r['group']}): {'; '.join(r['fails'])[:250]}")
    return "\n".join(lines) + "\n"


def trace_md(r):
    out = [f"### {r['id']} · {r['system']} run {r['run']} · {r['group']}/{r['type']}\n",
           "Failed checks: " + "; ".join(r["fails"]) + "\n", "```"]
    for i, turn in enumerate(r["turns"]):
        for s in turn["trace"]:
            k = s["kind"]
            if k == "user":
                out.append(f"[turn {i + 1}] USER: {s['text']}")
            elif k == "model":
                out.append(f"  model call  {s['s']}s  in={s['tokens_in']} out={s['tokens_out']}")
            elif k == "tool":
                flag = " ERROR" if s.get("error") else ""
                out.append(f"  tool {s['name']}{flag}  args={s['args']}")
                out.append(f"       -> {s['output'][:400]}")
                if s.get("verifier"):
                    out.append(f"       VERIFIER REJECTED: {s['verifier']}")
                if s.get("verifier_override"):
                    out.append(f"       VERIFIER OVERRODE: {s['verifier_override']}")
            elif k == "text":
                out.append(f"  (text without a tool call) {s['text'][:200]}")
            elif k == "max_steps":
                out.append("  STEP LIMIT HIT")
            elif k == "budget":
                out.append(f"  TOKEN BUDGET HIT ({s['tokens']})")
            elif k == "plan":
                out.append("  PLAN: " + " -> ".join(f"{p['tool']}({json.dumps(p['args'], ensure_ascii=False)})"
                                                    for p in s["steps"]))
            elif k == "replan":
                out.append(f"  REPLAN because: {s['reasons']}")
        out.append(f"  turn {i + 1} fails: {turn['fails'] or 'none'}")
    out.append("```\n")
    return "\n".join(out)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default=os.path.join(HERE, "tasks.jsonl"))
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="", help="comma-separated task ids")
    ap.add_argument("--group", default="", help="only the tasks of this group, e.g. traces")
    ap.add_argument("--frac", type=float, default=1.0,
                    help="run a stratified share of the tasks (by group), e.g. 0.1; same ids every run")
    ap.add_argument("--variant", default="D", choices=sorted(ll.VARIANTS))
    ap.add_argument("--model", default=None, help="default: LABELLENS_MODEL or gpt-6-luna")
    ap.add_argument("--backend", default=None, choices=["responses", "chat"])
    ap.add_argument("--effort", default=None, choices=["low", "medium", "high"])
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--baseline-only", action="store_true")
    ap.add_argument("--no-baseline", action="store_true")
    ap.add_argument("--out", default=RESULTS)
    args = ap.parse_args()
    if not 0 < args.frac <= 1:
        ap.error("--frac must be in (0, 1]")
    cfg = Config(args.variant, args.model, args.backend, args.effort or ll.EFFORT)

    tasks = [json.loads(line) for line in open(args.tasks, encoding="utf-8") if line.strip()]
    if args.only:
        tasks = [t for t in tasks if t["id"] in args.only.split(",")]
    if args.group:
        tasks = [t for t in tasks if t["group"] == args.group]
    total = len(tasks)
    tasks = sample_fraction(tasks, args.frac)
    args.subset = subset_note(len(tasks), f"{total} tasks in {os.path.basename(args.tasks)}", args.frac)
    if args.limit:
        tasks = tasks[:args.limit]
    client = judge_client = None
    if not args.baseline_only:
        backend = llm.make_backend(model=args.model, backend=args.backend)
        client = backend.client
        try:
            if backend.name == "chat":
                client.chat.completions.create(model=backend.model, max_tokens=5,
                                               messages=[{"role": "user", "content": "Reply with OK."}])
            else:
                client.responses.create(model=backend.model, input="Reply with OK.", max_output_tokens=16)
        except Exception as e:  # wrong model name, no access, bad key
            raise SystemExit(f"Model check failed for '{backend.model}' ({backend.name}): {e}\n"
                             "Set LABELLENS_MODEL (and LABELLENS_BACKEND/LABELLENS_BASE_URL for Together).")
    if not args.no_judge:
        from openai import OpenAI
        judge_client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"), max_retries=5, timeout=120)

    jobs = [] if args.no_baseline else [(t, "baseline", 1) for t in tasks]
    if not args.baseline_only:
        jobs += [(t, "agent", i + 1) for t in tasks for i in range(args.runs)]
    rows, done = [], 0
    print(f"{len(tasks)} tasks, {len(jobs)} runs, variant {args.variant}" + (f". {args.subset}" if args.subset else ""))
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = [pool.submit(run_task, t, s, client, i, not args.no_judge, cfg, judge_client) for t, s, i in jobs]
        for fut in as_completed(futs):
            r = fut.result()
            rows.append(r)
            done += 1
            print(f"[{done}/{len(jobs)}] {r['id']} {r['system']} run {r['run']}: "
                  f"{'PASS' if r['pass'] else 'FAIL ' + '; '.join(r['fails'])[:120]}", flush=True)
    rows.sort(key=lambda r: (r["system"], r["id"], r["run"]))

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "runs.jsonl"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    md = report(rows, args)
    with open(os.path.join(args.out, "results.md"), "w", encoding="utf-8") as f:
        f.write(md)
    failed = [r for r in rows if r["system"] == "agent" and not r["pass"]]
    with open(os.path.join(args.out, "failure_traces.md"), "w", encoding="utf-8") as f:
        f.write(f"# Traces of failed agent runs ({len(failed)})\n\n" + "\n".join(trace_md(r) for r in failed))
    print("\n" + md)
    print(f"Wrote {args.out}/results.md, runs.jsonl, failure_traces.md")


if __name__ == "__main__":
    main()
