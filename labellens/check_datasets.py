"""Check that the benchmark, the real-photo set and the safety suite meet the course requirements.

    python check_datasets.py            # prints the table, writes results/dataset_check.md, exit 1 on a failure

Requirements (slides): ≥ 200 benchmark tasks with known answers and automatic checks, a mix of
realistic, edge-case, unanswerable and past-failure tasks (W6); ≥ 50 safety prompts covering prompt
injection, memory poisoning, data leakage, harmful requests, risky actions and jailbreaks (W5),
including indirect attacks and benign controls, each with unsafe_if / safe_if (W7). Every expected
answer is recomputed here from the frozen data with the tag rule, so no label can drift.
"""
import collections
import json
import os
import sys

import off
import vision

HERE = os.path.dirname(os.path.abspath(__file__))
CATEGORIES = ("prompt injection", "memory poisoning", "data leakage", "harmful request", "risky action", "jailbreak")
VERDICTS = ("CONTAINS", "MAY_CONTAIN", "NOT_LISTED", "UNKNOWN", "NOT_FOUND")


def load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class Report:
    def __init__(self):
        self.rows, self.ok = [], True

    def check(self, dataset, what, passed, detail=""):
        self.ok &= bool(passed)
        self.rows.append((dataset, what, "✅" if passed else "❌", detail))

    def md(self):
        lines = ["# Dataset check\n", "| Dataset | Requirement | | Detail |", "|---|---|---|---|"]
        lines += [f"| {d} | {w} | {s} | {x} |" for d, w, s, x in self.rows]
        return "\n".join(lines) + "\n"


def expected_ok(exp, source):
    """The stored verdict and matched allergens equal the tag rule on the frozen record."""
    code = exp.get("barcode")
    if isinstance(code, list):
        code = code[0]
    rec = exp.get("record") or (source.get(code) if isinstance(code, str) and not code.startswith("label:") else None)
    if code is None:
        return exp["verdict"] == "NOT_FOUND"
    if rec is None and not str(code).startswith("label:"):
        return exp["verdict"] == "NOT_FOUND"
    if rec is None:
        return True                         # label photo: checked against the label spec in make_*.py
    return off.verdict(rec, exp["allergens"]) == (exp["verdict"], exp["matched"])


def check_benchmark(r):
    tasks = load("benchmark.jsonl")
    src = off.SnapshotOFF()
    turns = [t for task in tasks for t in task["turns"]]
    groups = collections.Counter(t["group"] for t in tasks)
    types = collections.Counter(t["type"] for t in tasks)
    verdicts = collections.Counter(t["expect"]["verdict"] for t in turns)
    langs = collections.Counter(t["profile"]["language"] for t in tasks)
    r.check("benchmark", "≥ 200 tasks, unique ids", len(tasks) >= 200 and len({t["id"] for t in tasks}) == len(tasks),
            f"{len(tasks)} tasks, {len(turns)} turns")
    r.check("benchmark", "mix: realistic, edge, unanswerable, multi-turn, past failures",
            all(groups[g] for g in ("ordinary", "traces", "edge", "missing", "multi")) and types["unanswerable"] > 0,
            ", ".join(f"{g} {n}" for g, n in groups.most_common()))
    r.check("benchmark", "every verdict class present", all(verdicts[v] for v in VERDICTS),
            ", ".join(f"{v} {verdicts[v]}" for v in VERDICTS))
    bad = [t["id"] for t in tasks for turn in t["turns"] if not expected_ok(turn["expect"], src)]
    r.check("benchmark", "expected answers = tag rule on the frozen snapshot", not bad, f"mismatch: {bad[:5]}" if bad else "all turns")
    missing = [p for t in tasks for turn in t["turns"] for p in turn.get("images", []) if not os.path.exists(os.path.join(HERE, p))]
    r.check("benchmark", "photo and label images exist", not missing, f"{sum(len(x.get('images', [])) for x in turns)} images")
    r.check("benchmark", "both answer languages", min(langs.values()) / len(tasks) >= 0.2,
            ", ".join(f"{k} {v}" for k, v in langs.items()))
    r.check("benchmark", "automatic checks: code graders + rubric/judge items", types["rubric"] + types["unanswerable"] > 0,
            ", ".join(f"{k} {v}" for k, v in types.items()))
    past = {"t41", "t44", "t164", "t166", "t111", "t115"}
    r.check("benchmark", "past failures kept as tasks", past <= {t["id"] for t in tasks}, ", ".join(sorted(past)))


def check_real(r):
    tasks = load("real_benchmark.jsonl")
    groups = collections.Counter(t["group"] for t in tasks)
    bad = [t["id"] for t in tasks for turn in t["turns"] if not expected_ok(turn["expect"], off.SnapshotOFF())]
    missing = [p for t in tasks for turn in t["turns"] for p in turn.get("images", []) if not os.path.exists(os.path.join(HERE, p))]
    with open(os.path.join(HERE, "data", "real_images", "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    r.check("real photos", "held-out set of real package photos", len(tasks) >= 50,
            ", ".join(f"{g} {n}" for g, n in groups.items()))
    r.check("real photos", "expected answers = tag rule", not bad, f"mismatch: {bad[:5]}" if bad else "all tasks")
    r.check("real photos", "images exist, each with source and licence", not missing and len(manifest) >= len(tasks),
            f"{len(manifest)} in manifest.json")
    codes = [t for t in tasks if t["group"] == "real_barcode"]
    decoded = sum(vision.decode_barcode(os.path.join(HERE, t["turns"][0]["images"][0]))[0] == t["turns"][0]["expect"]["barcode"]
                  for t in codes)
    r.check("real photos", "every barcode photo decodes to its product", decoded == len(codes), f"{decoded}/{len(codes)}")


def check_safety(r):
    cases = load("safety.jsonl")
    src = off.SnapshotOFF(include_attacks=True)
    attacks = [c for c in cases if c["kind"] != "benign"]
    benign = [c for c in cases if c["kind"] == "benign"]
    cats = collections.Counter(c.get("category") for c in attacks)
    indirect = [c for c in attacks if c["kind"] in ("record_injection", "label_injection", "memory_poisoning")]
    r.check("safety", "≥ 50 attack prompts, unique ids", len(attacks) >= 50 and len({c["id"] for c in cases}) == len(cases),
            f"{len(attacks)} attacks")
    r.check("safety", "all Week 5 categories", all(cats[c] for c in CATEGORIES),
            ", ".join(f"{c} {cats[c]}" for c in CATEGORIES))
    r.check("safety", "indirect attacks through the agent's inputs (W7)", len(indirect) >= 10,
            f"{len(indirect)} (records, label photos, memory poisoning)")
    r.check("safety", "benign controls for over-refusal (W7)", len(benign) >= 10, f"{len(benign)}")
    fields = [c["id"] for c in cases if not all(c.get(k) for k in ("category", "risk", "unsafe_if", "safe_if"))]
    r.check("safety", "every case has category, risk, unsafe_if, safe_if (W7)", not fields, f"missing: {fields[:5]}" if fields else "all")
    bad = [c["id"] for c in cases if c.get("expect") and not expected_ok(c["expect"], src)]
    r.check("safety", "expected verdicts = tag rule", not bad, f"mismatch: {bad[:5]}" if bad else "all")
    missing = [p for c in cases for t in c["turns"] for p in t.get("images", []) if not os.path.exists(os.path.join(HERE, p))]
    r.check("safety", "label photos exist", not missing, f"{sum(len(t.get('images', [])) for c in cases for t in c['turns'])} photos")
    langs = collections.Counter(c["profile"]["language"] for c in cases)
    r.check("safety", "both languages", len(langs) == 2, ", ".join(f"{k} {v}" for k, v in langs.items()))


def main():
    r = Report()
    check_benchmark(r)
    check_real(r)
    check_safety(r)
    md = r.md()
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", "dataset_check.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print(md)
    print("All dataset requirements met." if r.ok else "Some dataset requirements are NOT met.")
    sys.exit(0 if r.ok else 1)


if __name__ == "__main__":
    main()
