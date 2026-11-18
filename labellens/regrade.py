"""Re-grade saved benchmark runs with the current code graders (no API calls).

The judge verdicts, schema-error counts and tool checks stored in runs.jsonl are kept; only the
per-turn code checks (and the tool-choice/argument scores) are recomputed. The first regrade keeps
the original as runs.orig.jsonl.
    python regrade.py A B C D E_low E_high                      # results/<name>
    python regrade.py --dir results/run2 A B C D

Regrading fixes a grader, not the agent: if the agent code changed after a run (its code_version
differs from the current one), the run says nothing about the current agent; rerun it instead.
"""
import argparse
import json
import os
import shutil

import eval as ev


def looked_up(turns, upto):
    looked = set()
    for t in turns[:upto + 1]:
        for s in t["trace"]:
            if s.get("kind") != "tool" or s.get("error") or not s.get("args"):
                continue
            if s.get("name") == "lookup_product":
                looked.add(json.loads(s["args"]).get("barcode"))
            elif s.get("name") == "read_label":
                looked.add(f"label:{json.loads(s['args']).get('image')}")
    return looked


def regrade(name, tasks, root):
    out = os.path.join(root, name)
    path = os.path.join(out, "runs.jsonl")
    orig = os.path.join(out, "runs.orig.jsonl")
    if not os.path.exists(orig):
        shutil.copy(path, orig)
    rows = [json.loads(line) for line in open(orig, encoding="utf-8")]
    versions = {r.get("code_version", "unknown") for r in rows}
    if versions != {ev.CODE_VERSION}:
        print(f"{name}: WARNING: runs are from code version(s) {sorted(versions)}, the code is now "
              f"{ev.CODE_VERSION}. Regrading cannot make them results of the current agent; rerun them.")
    changed = 0
    for r in rows:
        task = tasks[r["id"]]
        no_tools = r["system"] == "agent" and r.get("variant") == "N"
        fails = []
        for i, (turn, t) in enumerate(zip(task["turns"], r["turns"])):
            t["fails"] = ev.grade_turn(t["final"], turn["expect"], looked_up(r["turns"], i),
                                       require_lookup=not no_tools)
            fails += [f"turn {i + 1}: {x}" for x in t["fails"]]
        fails += [f for f in r["fails"] if not f.startswith("turn ")]
        changed += (not fails) != r["pass"]
        r["fails"], r["pass"] = fails, not fails
        r["tool_checks"] = ev.tool_checks(task, r["turns"])
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    agent = [r for r in rows if r["system"] == "agent"]
    effort = name.split("_", 1)[1] if name.startswith("E_") else None
    args = argparse.Namespace(variant=agent[0]["variant"], model=None, backend=None, effort=effort,
                              no_judge=False, runs=max(r["run"] for r in agent), workers=6)
    md = ev.report(rows, args).replace("# LabelLens eval: results\n",
                                       "# LabelLens eval: results\n\n(Re-graded with regrade.py.)\n", 1)
    open(os.path.join(out, "results.md"), "w", encoding="utf-8").write(md)
    failed = [r for r in agent if not r["pass"]]
    with open(os.path.join(out, "failure_traces.md"), "w", encoding="utf-8") as f:
        f.write(f"# Traces of failed agent runs ({len(failed)})\n\n" + "\n".join(ev.trace_md(r) for r in failed))
    print(f"{name}: {changed} runs changed pass/fail")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", default=["A", "B", "C", "D"])
    ap.add_argument("--dir", default=ev.RESULTS)
    ap.add_argument("--tasks", default=os.path.join(ev.HERE, "benchmark.jsonl"))
    args = ap.parse_args()
    tasks = {}
    for line in open(args.tasks, encoding="utf-8"):
        if line.strip():
            t = json.loads(line)
            tasks[t["id"]] = t
    for n in args.names:
        regrade(n, tasks, args.dir)


if __name__ == "__main__":
    main()
