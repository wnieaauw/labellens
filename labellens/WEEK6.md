# Week 6 take-home: an eval harness for LabelLens

Team: Weihao Nie (NetID wnieaa, wnieaa@uw.edu) · Xuebin Zhang (NetID xuebiz, xuebiz@uw.edu)

Write-up with figures: `week6_report.pdf`.

Project: **LabelLens**, a verifier-grounded bilingual agent for food labels (see our proposal).
This harness is the one we will grow to 200+ tasks for Nov 24.

## Run

```bash
./run_hw6.sh                                   # offline tests, then agent x3 + baseline on all 50 tasks
LABELLENS_MODEL=gpt-4o-mini ./run_hw6.sh       # another model
python eval.py --baseline-only --no-judge      # baseline only, no API key needed
python eval.py --no-verifier                   # agent without the verifier (proposal variant A)
python make_tasks.py                           # regenerate tasks.jsonl
pytest -v tests/                               # 13 offline tests, scripted fake model
```

`run_hw6.sh` asks for the OpenAI key (hidden, not saved). Output goes to `results/`:
`results.md` (all tables), `failure_traces.md` (step-by-step trace of every failed agent run),
`runs.jsonl` (every run with its trace, answers and judge verdicts).

## Files

| File | What it is |
|---|---|
| `tasks.jsonl` | The 50 tasks, one per line |
| `make_tasks.py` | Hand-written questions, profiles and rubrics; computes expected answers from the snapshot and checks the mix |
| `labellens.py` | The agent (ReAct loop over Pydantic-typed tools + verifier) and the scripted baseline |
| `eval.py` | The harness: runs both systems, grades, writes the results |
| `data/off_snapshot.json` | 40 Open Food Facts products frozen on 2026-11-10 (`build_snapshot.py`) |
| `tests/test_offline.py` | Offline tests for the rule, graders, verifier and agent loop |

## Systems compared

- **Agent** (proposal variant B): ReAct loop on `LABELLENS_MODEL` (default GPT-6 Luna) with
  tools `get_profile`, `lookup_product`, `search_alternatives`, `final_answer`. `tool_choice`
  is `required`, so every turn ends in a schema-checked `final_answer` (verdict, matched
  allergens, Nutri-Score, NOVA, alternatives, answer text). The **verifier** recomputes the
  verdict and grades from the OFF records looked up in the session; on a mismatch it sends the
  problems back, up to 2 times, then overrides the structured fields. Max 8 model calls per turn.
  Conversation items persist across turns, so follow-ups work.
- **Baseline** (the script from the proposal): regex the barcode (UPC-A → EAN-13), look it up,
  apply the tag rule to the profile allergens, fill an English template. No model, no memory.

Both read the same frozen snapshot, so the expected answers cannot drift.

## The 50 tasks

Task mix:

| Group | n | What it tests |
|---|---|---|
| ordinary | 20 | Common U.S.-sold products; incl. 3 `tool` tasks (UPC-A, spaced and hyphenated barcodes) and 2 `rubric` tasks |
| traces | 10 | The allergen is only in `traces_tags` → MAY_CONTAIN, not CONTAINS |
| edge | 5 | No allergen data (UNKNOWN, ×2), no Nutri-Score (must not invent one, ×2), a Greek-language record |
| missing | 5 | `unanswerable`: 4 barcodes not in OFF + 1 product named without a barcode |
| multi | 10 | Follow-ups ("用中文再说一遍", "What about …?", "its Nutri-Score?"), alternatives, allergens added for a family member |

Six profiles: Mei (peanuts, milk; zh), Alex (gluten), Sam (soy), Lin (tree nuts, sesame; zh),
Jo (peanuts), Kim (eggs, milk). Expected verdicts over all 59 turns: 27 CONTAINS, 15 MAY_CONTAIN,
9 NOT_LISTED, 3 UNKNOWN, 5 NOT_FOUND. Traps include Nutella for a peanut allergy (tree nuts,
not peanuts → NOT_LISTED) and a product with no allergen list but a soy trace (→ MAY_CONTAIN).

Task format (one line, shortened):

```json
{"id": "t21", "type": "verdict", "group": "traces",
 "profile": {"name": "Jo", "allergens": ["en:peanuts"], "language": "en"},
 "turns": [{"user": "Nature Valley Oats 'N Honey bar 0016000264694 - OK for me?",
            "expect": {"barcode": "0016000264694", "verdict": "MAY_CONTAIN", "matched": ["en:peanuts"],
                       "nutriscore": "d", "nova": 4, "lang": "en", "alternatives": false, "allergens": ["en:peanuts"]}}]}
```

`tool` tasks add `"expected_call": {"name": "lookup_product", "barcode": "0038000265013"}`;
`rubric` and `unanswerable` tasks add `"rubric": [...]`.

## Grading

| Type | Grader |
|---|---|
| every turn (code) | verdict, barcode, Nutri-Score, NOVA equal the snapshot; product was looked up; each matched allergen is named in the answer (English or Chinese); "may contain"/traces wording for MAY_CONTAIN; answer language; alternatives in the same category, equal or better Nutri-Score, none of the allergens; no Nutri-Score claimed when OFF has none |
| `tool` | first `lookup_product` call has the expected EAN-13 (step check) |
| `rubric`, `unanswerable` | LLM judge (`LABELLENS_JUDGE_MODEL`, default same model): standard rubric (correct, grounded, complete, in policy) + the task's items; pass = yes on all |

A task passes only if every turn passes. Metrics: accuracy (pass^1 over all runs), model calls
per task, tool calls and tool-error rate, verifier rejections, latency avg/p50/p95, tokens per
task (in + out, judge excluded), pass@3, pass^3 (estimator from the lecture), tasks that flip.

## Results

Run of 2026-11-10 (`results/results.md`): model and judge `gpt-6-luna`, verifier on, agent 3 runs
per task (150 runs), baseline once (deterministic). Latency is wall time per task with 6 tasks in parallel.

| Metric | Agent (ReAct + verifier) | Baseline (script) |
|---|---|---|
| Accuracy (pass^1) | **94.7%** | 62.0% |
| pass@3 · pass^3 | **98% · 92%** | 62% · 62% (deterministic) |
| Avg turns (model calls) per task | 3.47 | 0 |
| Avg tool calls per task · tool error rate | 3.50 · 1.3% | 1.04 · 0% |
| Latency avg · p50 · p95 (s) | 6.74 · 5.45 · 14.33 | ~0 · ~0 · ~0 |
| Avg tokens per task (in + out) | 4,865 | 0 |
| Verifier rejections per task | 0.05 | – |

| Group | n | Agent | Baseline |
|---|---|---|---|
| ordinary | 20 | 98% | 70% |
| traces | 10 | 93% | 60% |
| edge | 5 | 100% | 100% |
| missing | 5 | 100% | 80% |
| multi | 10 | 83% | 20% |

The agent beats the baseline by 32.7 points; one standard error on 50 tasks is 7 points. The
baseline fails every Chinese answer (English template), every follow-up without a barcode,
alternatives, allergens added in the message, and the rubric tasks t19, t20 and t30. At 4,865
tokens per task the agent costs $0.0006 per task at GPT-6 Luna list prices.

**Tasks that flip** (pass/fail by run): `t20` ✗✓✓ and `t30` ✗✗✓ (judge items), `t41` ✓✗✗
(alternatives). **Always fails:** `t44` (alternatives). These numbers are from the code before the fix below.

**Other things the traces show.** All 7 tool errors are the same slip: on Chinese messages
(t19, t22, t41) the model wrote a 13-digit EAN as 14 digits (`00016000264694`); the tool's error
message made it retry correctly every time. In t20 run 1 the judge was right to fail
"OFF lists no trace allergens for either product": `traces_tags` is null there, which means
*no data*, not *no traces*. In t30 the agent warns correctly but twice did not explain
"contains" vs "may contain", which the rubric asked for.

## Failure trace: t44, "find me a snack without my allergens" (fails 3/3)

Kim (eggs, milk) asks about Cheetos Crunchy (CONTAINS milk, Nutri-Score E), then asks for an
alternative. From `results/failure_traces.md`, run 1, turn 2:

```
search_alternatives(barcode=0028400040112, allergens=[eggs, milk])
  -> [Lay's Classic Potato Chips 0028400090858, Nutri-Score d]          correct
lookup_product(0028400090858)                                            fine
final_answer(barcode=0028400090858, verdict=NOT_LISTED, nutriscore=d,
             alternatives=[0028400090858], answer="Lay's Classic … D, better than E …")
  -> VERIFIER REJECTED: alternatives ['0028400090858'] are not valid; use only search_alternatives results
final_answer(same, but alternatives=[])                                  accepted
```

**Which step went wrong:** the last step, filling `final_answer`. The text the user sees is right
(the one valid alternative, with the right grades), and the search and lookups were right. But the
model put the *alternative's* barcode in `barcode`, so the structured answer describes Lay's
instead of the Cheetos the user asked about, and lists Lay's as an alternative to itself.

**Why:** our schema was ambiguous. `barcode` was described as "the barcode the answer is about",
and in an alternatives turn the model read that as the alternative. The verifier then made
it worse: it checked the alternative against itself (same code, so "invalid"), and its message
("use only search_alternatives results") was wrong for this case, since the code *was* a
search result. The model could not see what to fix, so it deleted the alternatives to get
accepted, and the verifier accepted a final answer that had dropped the recommendation. t41
fails the same way in runs 2 and 3. The structured end-state check caught these failures
(lecture quiz 3).

**Fix** (in the code now, regression test `test_verifier_explains_alternative_put_in_barcode`):

- The `barcode` description and system-prompt rule 5 now say that `barcode`, verdict and grades
  stay those of the original product, and replacements go only in `alternatives`.
- The verifier now detects "barcode listed as its own alternative" and says exactly that.
- Two smaller prompt rules come from the traces above: never change a 13-digit code, and null
  `traces_tags` means no data.

**After the fix** (`results/after_fix/`, the 6 tasks that failed or errored, 3 runs each):

| Task | Before (3 runs) | After (3 runs) | What changed |
|---|---|---|---|
| `t44` alternatives | ✗✗✗ | ✓✓✓ | `barcode` = Cheetos, `alternatives` = [Lay's]; 0 verifier rejections |
| `t41` alternatives | ✓✗✗ | ✓✓✓ | `barcode` = original bar, `alternatives` = [Fig Bar] |
| `t20` null traces | ✗✓✓ | ✓✓✓ | now says "trace information is unavailable", not "no traces" |
| `t19`, `t22` 14-digit slip | ✓✓✓ (with tool errors) | ✓✓✓ | tool errors 4 → 0 |
| `t30` explain "may contain" | ✗✗✓ | ✗✗✗ | still fails |

Agent on these 6: 10/18 → 15/18 runs pass; tool errors 7 → 0; verifier rejections 7 → 0.
`t30` fails because the agent gives the correct warning ("may contain milk; traces are a risk
for you") but does not explain what "contains" and "may contain" mean. Next fix: a prompt rule
to explain a label term when the user asks about the label.
