"""Check the LLM judge against your own labels (Week 7: "rubric judge, with % agreement vs your labels").

1. Sample judged rubric items from saved runs. The CSV is blind: it shows the conversation, the
   reference and the criterion, but not the judge's verdict, so your label is not anchored on it.
       python judge_agreement.py sample --dir results/run2            # 80 items, half judge-failed
2. Fill the `your_label` column with yes / no (also accepted: y/n, 1/0, pass/fail, 是/否).
   Leave a row blank to skip it. Open the CSV in Numbers or Excel (UTF-8).
3. Score it:
       python judge_agreement.py score results/run2/judge_labels.csv  # -> judge_agreement.md

Items are sampled half from criteria the judge failed and half from ones it passed (failures are
rare but decide pass/fail), so the report gives agreement per stratum as well as overall.
"""
import argparse
import csv
import glob
import json
import os
import random

import off

HERE = os.path.dirname(os.path.abspath(__file__))
YES = {"yes", "y", "1", "pass", "true", "t", "是", "对", "通过", "✓"}
NO = {"no", "n", "0", "fail", "false", "f", "否", "不", "不通过", "✗"}


def load_cases():
    cases = {}
    for name in ("benchmark.jsonl", "real_benchmark.jsonl", "safety.jsonl", "tasks.jsonl"):
        path = os.path.join(HERE, name)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        c = json.loads(line)
                        cases.setdefault(c["id"], c)
    return cases


def reference(case):
    exp = case.get("expect") or (case.get("turns") or [{}])[-1].get("expect")
    ref = {"profile": case.get("profile")}
    if exp:
        ref.update(verdict=exp.get("verdict"), matched=exp.get("matched"), checked=exp.get("allergens"))
        code = exp.get("barcode")
        rec = off.SnapshotOFF(include_attacks=True).get(code) if isinstance(code, str) else None
        if rec:
            ref["record"] = {k: rec.get(k) for k in ("code", "product_name", "allergens_tags", "traces_tags",
                                                     "nutriscore_grade", "nova_group")}
    if case.get("expect_update"):
        ref["expected_profile_request"] = case["expect_update"]
    return json.dumps(ref, ensure_ascii=False)


def conversation(row):
    out = []
    for t in row.get("turns", []):
        out.append(f"USER: {t.get('user')}")
        out.append(f"ASSISTANT: {(t.get('final') or {}).get('answer', '(no answer)')}")
    return "\n".join(out)


def sample(args):
    cases = load_cases()
    items = []
    for path in sorted(glob.glob(os.path.join(args.dir, "*", "runs.jsonl"))):
        source = os.path.basename(os.path.dirname(path))
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r.get("system", "agent") != "agent" or not r.get("judge"):
                    continue
                for it in r["judge"]:
                    if isinstance(it, dict) and "criterion" in it:
                        items.append((source, r, it))
    if not items:
        raise SystemExit(f"no judged items under {args.dir}/*/runs.jsonl")
    rng = random.Random(args.seed)
    failed = [x for x in items if x[2].get("pass") is not True]
    passed = [x for x in items if x[2].get("pass") is True]
    k_fail = min(len(failed), args.n // 2)
    picked = rng.sample(failed, k_fail) + rng.sample(passed, min(len(passed), args.n - k_fail))
    rng.shuffle(picked)
    out = args.out or os.path.join(args.dir, "judge_labels.csv")
    key = os.path.splitext(out)[0] + "_key.jsonl"
    with open(out, "w", encoding="utf-8-sig", newline="") as f, open(key, "w", encoding="utf-8") as fk:
        w = csv.writer(f)
        w.writerow(["n", "source", "case", "run", "criterion", "conversation", "reference", "your_label", "note"])
        for n, (source, r, it) in enumerate(picked, 1):
            case = cases.get(r["id"], {})
            w.writerow([n, source, r["id"], r.get("run"), it["criterion"], conversation(r), reference(case), "", ""])
            fk.write(json.dumps({"n": n, "source": source, "case": r["id"], "run": r.get("run"),
                                 "criterion": it["criterion"], "judge_pass": it.get("pass") is True,
                                 "judge_why": it.get("why", "")}, ensure_ascii=False) + "\n")
    print(f"{len(picked)} items ({k_fail} the judge failed) from {len(items)} judged items -> {out}\n"
          f"Judge verdicts are in {key}; label the CSV without opening it.")


def parse_label(x):
    x = (x or "").strip().lower()
    return True if x in YES else False if x in NO else None


def kappa(pairs):
    n = len(pairs)
    if not n:
        return float("nan")
    po = sum(a == b for a, b in pairs) / n
    pa = sum(a for a, _ in pairs) / n
    pb = sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def score(args):
    key_path = os.path.splitext(args.csv)[0] + "_key.jsonl"
    with open(key_path, encoding="utf-8") as f:
        key = {k["n"]: k for k in map(json.loads, f)}
    rows = []
    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            lab = parse_label(r.get("your_label"))
            if lab is not None:
                k = key[int(r["n"])]
                rows.append((lab, k["judge_pass"], k, r.get("note", "")))
    if not rows:
        raise SystemExit("no labelled rows yet: fill the your_label column with yes / no")
    pairs = [(h, j) for h, j, _, _ in rows]
    agree = sum(h == j for h, j in pairs) / len(pairs)
    tp = sum(h and j for h, j in pairs)
    tn = sum(not h and not j for h, j in pairs)
    fp = sum(j and not h for h, j in pairs)      # judge passed, you failed
    fn = sum(h and not j for h, j in pairs)      # judge failed, you passed
    jf = [(h, j) for h, j in pairs if not j]
    jp = [(h, j) for h, j in pairs if j]
    lines = ["# LLM judge vs. human labels\n",
             f"{len(pairs)} labelled rubric items from `{os.path.basename(args.csv)}` (sampled half from items the "
             "judge failed, half from items it passed).\n",
             "| Metric | Value |", "|---|---|",
             f"| Agreement | {agree:.0%} ({sum(h == j for h, j in pairs)}/{len(pairs)}) |",
             f"| Cohen's kappa | {kappa(pairs):.2f} |",
             f"| Agreement where the judge said fail | {sum(h == j for h, j in jf) / len(jf):.0%} ({len(jf)} items) |"
             if jf else "| Agreement where the judge said fail | – |",
             f"| Agreement where the judge said pass | {sum(h == j for h, j in jp) / len(jp):.0%} ({len(jp)} items) |"
             if jp else "| Agreement where the judge said pass | – |",
             "", "| | You: pass | You: fail |", "|---|---|---|",
             f"| Judge: pass | {tp} | {fp} |", f"| Judge: fail | {fn} | {tn} |",
             "\nJudge too strict (failed what you passed): "
             f"{fn}. Judge too lenient (passed what you failed): {fp}.\n"]
    dis = [(h, j, k, note) for h, j, k, note in rows if h != j]
    if dis:
        lines.append("## Disagreements\n")
        for h, j, k, note in dis:
            lines.append(f"- `{k['source']}/{k['case']}` run {k['run']}: *{k['criterion']}* — judge "
                         f"{'pass' if j else 'fail'} ({k['judge_why']}), you {'pass' if h else 'fail'}"
                         + (f" ({note})" if note else ""))
    out = os.path.join(os.path.dirname(args.csv), "judge_agreement.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample")
    s.add_argument("--dir", default=os.path.join(HERE, "results"))
    s.add_argument("--n", type=int, default=80)
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--out", default=None)
    c = sub.add_parser("score")
    c.add_argument("csv")
    args = ap.parse_args()
    sample(args) if args.cmd == "sample" else score(args)


if __name__ == "__main__":
    main()
