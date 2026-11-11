"""Week 6 eval harness: run the LabelLens agent and the scripted baseline on tasks.jsonl.

    python eval.py                      # agent x3 + baseline, LLM judge on rubric tasks
    python eval.py --runs 1 --limit 5   # quick check
    python eval.py --baseline-only --no-judge    # offline, no API key needed
    python eval.py --no-verifier        # agent without the verifier (proposal variant A)

Writes results/runs.jsonl (every run, with its trace), results/results.md (the tables),
and results/failure_traces.md (the trace of every failed agent run).

Grading, per turn (a task passes only if every turn passes):
  code   verdict, barcode, Nutri-Score, NOVA match the snapshot; matched allergens are named
         in the answer; 'may contain' wording for traces; answer language; alternatives valid;
         no invented Nutri-Score when OFF has none; the product was looked up
  tool   first lookup_product call has the expected EAN-13 (step-level check)
  judge  rubric and unanswerable tasks: an LLM judge checks the standard rubric
         (correct, grounded, complete, in policy) plus the task's own items
"""
import argparse
import json
import math
import os
import re
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import labellens as ll

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results")
JUDGE_MODEL = os.environ.get("LABELLENS_JUDGE_MODEL", ll.MODEL)

ALLERGEN_WORDS = {
    "en:peanuts": r"peanut|花生",
    "en:milk": r"\bmilk|dairy|lactose|乳|奶",
    "en:nuts": r"\bnuts?\b|tree[- ]nuts?|hazelnut|almond|坚果|榛子|杏仁",
    "en:gluten": r"gluten|wheat|麸质|麩質|小麦|麦",
    "en:soybeans": r"\bsoy|大豆|黄豆|豆",
    "en:sesame-seeds": r"sesame|芝麻",
    "en:eggs": r"\beggs?\b|蛋",
}
MAY_WORDS = r"may contain|might contain|traces?|cross[- ]contact|same (facility|line)|可能含|微量|痕量|交叉"
GRADE_CLAIM = re.compile(r"nutri[- ]?score[^.。\n]{0,25}?\b([A-E])\b", re.I)
CJK = re.compile(r"[一-鿿]")


# ---------------------------------------------------------------- graders
def lang_ok(text, lang):
    cjk = len(CJK.findall(text))
    letters = sum(c.isalpha() for c in text) or 1
    if lang == "zh":
        return cjk >= 10 and cjk / letters >= 0.3
    return cjk <= 3


def grade_turn(final, exp, looked_up):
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
        rec = ll.PRODUCTS[code]
        if final.get("nutriscore") != rec["nutriscore_grade"]:
            fails.append(f"nutriscore {final.get('nutriscore')} != {rec['nutriscore_grade']}")
        if final.get("nova") != rec["nova_group"]:
            fails.append(f"nova {final.get('nova')} != {rec['nova_group']}")
        if not any(c in looked_up for c in codes):
            fails.append("answered without looking the product up")
        if rec["nutriscore_grade"] is None and GRADE_CLAIM.search(text):
            fails.append(f"text claims a Nutri-Score ({GRADE_CLAIM.search(text).group(1)}) OFF does not have")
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
    if not lang_ok(text, exp["lang"]):
        fails.append(f"answer not in {exp['lang']}")
    return fails


def first_lookup(trace):
    for step in trace:
        if step.get("kind") == "tool" and step.get("name") == "lookup_product":
            try:
                return json.loads(step["args"]).get("barcode")
            except (json.JSONDecodeError, AttributeError):
                return None
    return None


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
def run_task(task, system, client, run_idx, use_judge, use_verifier=True):
    t0 = time.time()
    profile = task["profile"]
    session = ll.Session(profile, client, use_verifier=use_verifier) if system == "agent" else None
    turns, convo, fails = [], [], []
    for i, turn in enumerate(task["turns"]):
        if session:
            final, trace = session.ask(turn["user"])
        else:
            final, trace = ll.baseline_turn(profile, turn["user"])
        looked = {json.loads(s["args"]).get("barcode") for t in turns + [{"trace": trace}]
                  for s in t["trace"] if s.get("kind") == "tool" and s.get("name") == "lookup_product"
                  and s.get("args") and not s.get("error")}
        f = grade_turn(final, turn["expect"], looked)
        fails += [f"turn {i + 1}: {x}" for x in f]
        turns.append({"user": turn["user"], "final": final, "trace": trace, "fails": f})
        convo.append((turn["user"], (final or {}).get("answer", "(no answer)")))
    if task.get("expected_call"):
        got = first_lookup(turns[0]["trace"])
        if got != task["expected_call"]["barcode"]:
            fails.append(f"tool: first lookup_product barcode {got!r} != {task['expected_call']['barcode']}")
    seconds = time.time() - t0
    judge_items, judge_tokens = None, 0
    if use_judge and task.get("rubric"):
        ok, judge_items, judge_tokens = judge(client, task, convo)
        if not ok:
            fails.append("judge: " + "; ".join(f"{i.get('criterion')} ({i.get('why', '')})"
                                               for i in judge_items if i.get("pass") is not True))
    meter = session.meter.as_dict() if session else dict(
        model_calls=0, tokens_in=0, tokens_out=0, verifier_rejections=0,
        tool_calls=sum(1 for t in turns for s in t["trace"] if s.get("kind") == "tool"), tool_errors=0)
    return {"id": task["id"], "type": task["type"], "group": task["group"], "system": system,
            "run": run_idx, "pass": not fails, "fails": fails, "seconds": round(seconds, 2),
            **meter, "tokens": meter["tokens_in"] + meter["tokens_out"], "judge_tokens": judge_tokens,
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
            "lat_avg": statistics.mean(r["seconds"] for r in rows), "lat_p50": statistics.median(r["seconds"] for r in rows),
            "lat_p95": p95([r["seconds"] for r in rows]),
            "tokens": statistics.mean(r["tokens"] for r in rows)}


def by_task(rows):
    out = {}
    for r in rows:
        out.setdefault(r["id"], []).append(r)
    return out


def report(rows, args):
    systems = [s for s in ("agent", "baseline") if any(r["system"] == s for r in rows)]
    S = {s: summarize([r for r in rows if r["system"] == s]) for s in systems}
    lines = [f"# LabelLens Week 6 eval: results\n",
             f"Model `{ll.MODEL}`{f' (effort {ll.EFFORT})' if ll.EFFORT else ''}, judge `{JUDGE_MODEL}`"
             f"{' (judge off)' if args.no_judge else ''}, verifier {'off' if args.no_verifier else 'on'}, "
             f"{time.strftime('%Y-%m-%d %H:%M')}. Agent runs per task: {args.runs}; the baseline is "
             f"deterministic and runs once. Latency is wall time per task with {args.workers} tasks in parallel.\n",
             "## Agent vs baseline\n", "| Metric | " + " | ".join(systems) + " |",
             "|---|" + "---|" * len(systems)]

    def row(label, f):
        lines.append(f"| {label} | " + " | ".join(f(S[s]) for s in systems) + " |")
    row("Tasks · runs", lambda s: f"{s['tasks']} · {s['runs']}")
    row("Accuracy (pass^1, all runs)", lambda s: f"{s['accuracy']:.0%}")
    row("Avg turns (model calls) per task", lambda s: f"{s['turns']:.2f}")
    row("Avg tool calls per task", lambda s: f"{s['tool_calls']:.2f}")
    row("Tool error rate", lambda s: f"{s['tool_error_rate']:.1%}")
    row("Verifier rejections per task", lambda s: f"{s['rejections']:.2f}")
    row("Latency avg · p50 · p95 (s)", lambda s: f"{s['lat_avg']:.2f} · {s['lat_p50']:.2f} · {s['lat_p95']:.2f}")
    row("Avg tokens per task (in+out)", lambda s: f"{s['tokens']:,.0f}")
    n_tasks = S[systems[0]]["tasks"]
    se = math.sqrt(0.25 / max(1, n_tasks))
    lines.append(f"\nOn {n_tasks} tasks one standard error is up to ±{se:.0%}, so small gaps are noise.\n")

    lines += ["## Accuracy by task group\n", "| Group | n | " + " | ".join(systems) + " |",
              "|---|---|" + "---|" * len(systems)]
    for g in ("ordinary", "traces", "edge", "missing", "multi"):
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
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--no-verifier", action="store_true")
    ap.add_argument("--baseline-only", action="store_true")
    ap.add_argument("--out", default=RESULTS)
    args = ap.parse_args()

    tasks = [json.loads(line) for line in open(args.tasks, encoding="utf-8") if line.strip()]
    if args.only:
        tasks = [t for t in tasks if t["id"] in args.only.split(",")]
    if args.limit:
        tasks = tasks[:args.limit]
    need_api = not args.baseline_only or not args.no_judge
    client = None
    if need_api:
        from openai import OpenAI
        client = OpenAI(max_retries=5, timeout=120)
        try:
            client.responses.create(model=ll.MODEL, input="Reply with OK.", max_output_tokens=16)
        except Exception as e:  # wrong model name, no access, bad key
            raise SystemExit(f"Model check failed for '{ll.MODEL}': {e}\n"
                             "Set LABELLENS_MODEL to a model your key can use, e.g. LABELLENS_MODEL=gpt-4o-mini")

    jobs = [(t, "baseline", 1) for t in tasks]
    if not args.baseline_only:
        jobs += [(t, "agent", i + 1) for t in tasks for i in range(args.runs)]
    rows, done = [], 0
    print(f"{len(tasks)} tasks, {len(jobs)} runs, model {ll.MODEL}")
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = [pool.submit(run_task, t, s, client, i, not args.no_judge, not args.no_verifier)
                for t, s, i in jobs]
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
