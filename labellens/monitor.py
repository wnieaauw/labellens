"""Monitoring for the hosted app, from the trace log that telemetry.py writes (Week 6:
"watch a few signals, alert on changes"; "every production failure becomes a test").

    python monitor.py                         # signals for the last 7 days of ./traces, with alerts
    python monitor.py --dir traces --days 1
    python monitor.py export                  # failing traces -> traces/new_tasks.jsonl (to review)

Signals and alert thresholds follow the Week 6 slide: thumbs-down rate (task success proxy) up 2x
vs. the previous period, p95 latency > 15 s (per request and per tool), tokens per request > 2x
the previous period, tool error rate > 5% (per tool), max-turns hit rate > 1%, and any safety flag
(blocked inputs, verifier overrides, profile-change requests).

`export` writes one candidate task per failing request (thumbs down, no answer, step or token cap,
verifier override, tool error) in the benchmark format, with the expected verdict filled in by
the tag rule when the product is in the frozen snapshot. Each has "needs_review": true: check the
expectation, then add it to benchmark.jsonl and rerun the eval.
"""
import argparse
import glob
import json
import math
import os
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

import off

HERE = os.path.dirname(os.path.abspath(__file__))


def load(directory):
    traces, feedback = {}, defaultdict(list)
    for path in sorted(glob.glob(os.path.join(directory, "*.jsonl"))):
        if os.path.basename(path) == "new_tasks.jsonl":
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if e.get("type") == "trace":
                    traces[e["trace_id"]] = e
                elif e.get("type") == "feedback":
                    feedback[e["trace_id"]].append(e["value"])
    for tid, values in feedback.items():
        if tid in traces:
            traces[tid]["feedback"] = values[-1]          # the last click counts
    return list(traces.values())


def ts(e):
    return datetime.fromisoformat(e["ts"])


def p95(xs):
    xs = sorted(x for x in xs if x is not None)
    return xs[min(len(xs) - 1, math.ceil(0.95 * len(xs)) - 1)] if xs else float("nan")


def signals(rows):
    if not rows:
        return None
    attrs = [r["attributes"] for r in rows]
    answered = [r for r in rows if not any(f.startswith("blocked") for f in r["attributes"]["labellens.flags"])]
    rated = [r for r in rows if r.get("feedback") in ("up", "down")]
    tools = defaultdict(lambda: {"calls": 0, "errors": 0, "ms": []})
    for r in rows:
        for sp in r["spans"]:
            if sp.get("gen_ai.operation.name") == "execute_tool":
                t = tools[sp["gen_ai.tool.name"]]
                t["calls"] += 1
                t["errors"] += bool(sp.get("error"))
                t["ms"].append(sp.get("duration_ms"))
    flags = Counter(f for a in attrs for f in a["labellens.flags"])
    return {
        "requests": len(rows), "sessions": len({r["session_id"] for r in rows}),
        "answered": len(answered),
        "down_rate": sum(r["feedback"] == "down" for r in rated) / len(rated) if rated else float("nan"),
        "rated": len(rated),
        "p50_s": statistics.median(r["duration_ms"] for r in answered) / 1000 if answered else float("nan"),
        "p95_s": p95([r["duration_ms"] for r in answered]) / 1000 if answered else float("nan"),
        "tokens": statistics.mean(a["gen_ai.usage.input_tokens"] + a["gen_ai.usage.output_tokens"]
                                  for a in (r["attributes"] for r in answered)) if answered else float("nan"),
        "cost": sum(a.get("labellens.cost_usd", 0) for a in attrs),
        "tool_err": sum(t["errors"] for t in tools.values()) / max(1, sum(t["calls"] for t in tools.values())),
        "max_turns": flags["max_steps"] / len(answered) if answered else float("nan"),
        "tools": tools, "flags": flags,
        "verdicts": Counter(a["labellens.verdict"] for a in attrs if a["labellens.verdict"]),
        "versions": Counter(a["labellens.code_version"] for a in attrs),
    }


def fmt(x, kind):
    if isinstance(x, float) and math.isnan(x):
        return "–"
    return {"pct": f"{x:.1%}", "s": f"{x:.1f} s", "n": f"{x:,.0f}", "usd": f"${x:.4f}"}[kind]


def alerts(cur, prev):
    out = []
    if not cur:
        return out
    if prev and not math.isnan(cur["down_rate"]) and not math.isnan(prev["down_rate"]) \
            and prev["down_rate"] > 0 and cur["down_rate"] >= 2 * prev["down_rate"]:
        out.append(f"thumbs-down rate doubled: {prev['down_rate']:.1%} -> {cur['down_rate']:.1%}")
    if cur["p95_s"] > 15:
        out.append(f"p95 latency {cur['p95_s']:.1f} s > 15 s")
    for name, t in cur["tools"].items():
        if p95(t["ms"]) > 15000:
            out.append(f"{name}: p95 {p95(t['ms']) / 1000:.1f} s > 15 s")
        if t["calls"] >= 20 and t["errors"] / t["calls"] > 0.05:
            out.append(f"{name}: error rate {t['errors'] / t['calls']:.1%} > 5%")
    if prev and not math.isnan(prev["tokens"]) and cur["tokens"] > 2 * prev["tokens"]:
        out.append(f"tokens per request doubled: {prev['tokens']:,.0f} -> {cur['tokens']:,.0f}")
    if cur["max_turns"] > 0.01:
        out.append(f"max-turns hit rate {cur['max_turns']:.1%} > 1%")
    safety = {k: v for k, v in cur["flags"].items() if k.startswith("blocked") or k.startswith("verifier_override")}
    if safety:
        out.append("safety flags: " + ", ".join(f"{k} ×{v}" for k, v in sorted(safety.items())))
    if len(cur["versions"]) > 1:
        out.append(f"{len(cur['versions'])} code versions in this period: compare them separately")
    return out


def report(rows, days):
    end = max((ts(r) for r in rows), default=datetime.now(timezone.utc))
    cur_rows = [r for r in rows if ts(r) > end - timedelta(days=days)]
    prev_rows = [r for r in rows if end - timedelta(days=2 * days) < ts(r) <= end - timedelta(days=days)]
    cur, prev = signals(cur_rows), signals(prev_rows)
    if not cur:
        return "No traces in this period.\n"
    lines = [f"# LabelLens monitoring: last {days} day(s) to {end:%Y-%m-%d %H:%M} UTC\n",
             "| Signal | This period | Previous period | Alert when |", "|---|---|---|---|"]

    def row(label, key, kind, when):
        lines.append(f"| {label} | {fmt(cur[key], kind)} | {fmt(prev[key], kind) if prev else '–'} | {when} |")
    lines.append(f"| Requests · sessions | {cur['requests']} · {cur['sessions']} | "
                 f"{(str(prev['requests']) + ' · ' + str(prev['sessions'])) if prev else '–'} | |")
    row("Thumbs-down rate (of rated)", "down_rate", "pct", "↑ 2×")
    row("Latency p50", "p50_s", "s", "")
    row("Latency p95", "p95_s", "s", "> 15 s")
    row("Tokens per request", "tokens", "n", "> 2× previous")
    row("Tool error rate", "tool_err", "pct", "> 5% per tool")
    row("Max-turns hit rate", "max_turns", "pct", "> 1%")
    row("Cost (USD)", "cost", "usd", "")
    lines += ["\n| Tool | Calls | Error rate | p95 |", "|---|---|---|---|"]
    for name, t in sorted(cur["tools"].items()):
        lines.append(f"| {name} | {t['calls']} | {t['errors'] / max(1, t['calls']):.1%} | "
                     f"{fmt(p95(t['ms']) / 1000, 's')} |")
    lines.append("\nFlags: " + (", ".join(f"{k} ×{v}" for k, v in cur["flags"].most_common()) or "none")
                 + ". Verdicts: " + (", ".join(f"{k} ×{v}" for k, v in cur["verdicts"].most_common()) or "none") + ".")
    al = alerts(cur, prev)
    lines += ["\n## Alerts\n"] + ([f"- {a}" for a in al] if al else ["None."])
    return "\n".join(lines) + "\n"


def failing(r):
    f = r["attributes"]["labellens.flags"]
    return (r.get("feedback") == "down" or "no_answer" in f or "max_steps" in f or "token_cap" in f
            or "verifier_override" in f or r["attributes"]["labellens.tool_errors"] > 0)


def export(rows, out):
    """Failing traces -> candidate tasks (benchmark format) for review. Multi-turn sessions keep their
    earlier turns, so the follow-up is replayed in context."""
    by_session = defaultdict(list)
    for r in sorted(rows, key=lambda r: (r["session_id"], r["turn"])):
        by_session[r["session_id"]].append(r)
    tasks = []
    for r in rows:
        if not failing(r) or any(f.startswith("blocked") for f in r["attributes"]["labellens.flags"]):
            continue
        history = [x for x in by_session[r["session_id"]] if x["turn"] <= r["turn"]]
        profile = r["input"]["profile"]
        turns = []
        for x in history:
            code = x["attributes"]["labellens.barcode"]
            rec = off.PRODUCTS.get(code) if code else None
            exp = None
            if rec:
                v, matched = off.verdict(rec, profile.get("allergens", []))
                exp = {"barcode": code, "verdict": v, "matched": matched, "allergens": profile.get("allergens", []),
                       "nutriscore": rec.get("nutriscore_grade"), "nova": rec.get("nova_group"),
                       "lang": profile.get("language", "en"), "alternatives": False}
            turns.append({"user": x["input"]["message"], "expect": exp,
                          "observed": {"verdict": x["attributes"]["labellens.verdict"], "answer": x["output"]}})
        reason = ("thumbs down" if r.get("feedback") == "down" else
                  ", ".join(f for f in r["attributes"]["labellens.flags"]) or "tool error")
        tasks.append({"id": f"prod-{r['trace_id'][:8]}", "type": "verdict", "group": "production",
                      "profile": {k: profile.get(k) for k in ("allergens", "language")}, "turns": turns,
                      "needs_review": True, "why_exported": reason, "trace_id": r["trace_id"],
                      "code_version": r["attributes"]["labellens.code_version"]})
    with open(out, "w", encoding="utf-8") as f:
        for t in tasks:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    return tasks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", default="report", choices=["report", "export"])
    ap.add_argument("--dir", default=os.environ.get("LABELLENS_TRACE_DIR") or os.path.join(HERE, "traces"))
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    rows = load(args.dir)
    if args.cmd == "export":
        out = args.out or os.path.join(args.dir, "new_tasks.jsonl")
        tasks = export(rows, out)
        print(f"{len(tasks)} failing requests -> {out}. Review each expectation, then add it to benchmark.jsonl.")
    else:
        md = report(rows, args.days)
        print(md)


if __name__ == "__main__":
    main()
