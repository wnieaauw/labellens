# LabelLens eval: results

(Re-graded with regrade.py.)

Code version `cd0e3c91dade`. Variant **D** (plan, verifier on), model `gpt-6-luna` via `responses`, judge `gpt-6-luna`, 2026-11-18 19:14. Agent runs per task: 3; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent | baseline |
|---|---|---|
| Tasks · runs | 55 · 165 | 55 · 55 |
| Accuracy (pass^1, all runs) | 95% | 20% |
| Avg turns (model calls) per task | 3.05 | 0.00 |
| Avg tool calls per task | 3.38 | 0.40 |
| Tool error rate | 0.0% | 0.0% |
| Tool choice: needed tool called | 95.5% | 25.7% |
| Tool arguments: lookup barcode = typed code | nan% | nan% |
| Barcode arguments corrected by code, per task | 0.000 | 0.000 |
| Verifier rejections · replans per task | 0.00 · 0.05 | 0.00 · 0.00 |
| OFF reads per task | 0.33 | 0.40 |
| Tagged-allergen recall | 94.0% | 28.2% |
| Cost per task (USD) | $0.00158 | $0.00000 |
| Latency avg · p50 · p95 (s) | 13.24 · 12.33 · 27.33 | 0.10 · 0.10 · 0.15 |
| Avg tokens per task (in+out) | 11,726 | 0 |

On 55 tasks one standard error is up to ±7%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent | baseline |
|---|---|---|---|
| real_barcode | 19 | 91% | 58% |
| real_label | 36 | 97% | 0% |

## Consistency over 3 agent runs

| Metric | Agent |
|---|---|
| pass^1 | 95% |
| pass@3 (at least 1 of 3 passes) | 96% |
| pass^3 (all 3 pass) | 95% |
| Tasks that flip | 1 |
| Tasks that always fail | 2 |

Tasks that flip (✓ pass, ✗ fail, by run):

- `r012` ✗✗✓: turn 1: answered without looking the product up; turn 1: barcode label:1 != 8480000334886; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_LISTED != MAY_CONTAIN; turn 1: verdict UNKNOWN != MAY_CONTAIN

Tasks that fail on every run:

- `r001`: turn 1: answered without looking the product up; turn 1: barcode label:1 != 0016000264694; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict UNKNOWN != MAY_CONTAIN
- `r025`: turn 1: verdict MAY_CONTAIN != CONTAINS; turn 1: verdict NOT_LISTED != CONTAINS

## Baseline failures

- `r001` (real_barcode): turn 1: answer not in zh
- `r004` (real_barcode): turn 1: answer not in zh
- `r007` (real_barcode): turn 1: answer not in zh
- `r011` (real_barcode): turn 1: answer not in zh
- `r013` (real_barcode): turn 1: answer not in zh
- `r016` (real_barcode): turn 1: answer not in zh
- `r017` (real_barcode): turn 1: answer not in zh
- `r018` (real_barcode): turn 1: answer not in zh
- `r020` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r021` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode 0851921006448 != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten; turn 1: answer not in zh
- `r022` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r023` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten; turn 1: answer not in zh
- `r024` (real_label): turn 1: verdict NOT_FOUND != MAY_CONTAIN; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten; turn 1: answer does not say 'may contain' / traces
- `r025` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:nuts; turn 1: answer not in zh
- `r026` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r027` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer not in zh
- `r028` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:milk
- `r029` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r030` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:milk; turn 1: answer not in zh
- `r031` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer not in zh
- `r032` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:milk
- `r033` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode 0029737700144 != label:1; turn 1: answered without looking the product up
- `r034` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:peanuts; turn 1: answer not in zh
- `r035` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r036` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode 0016741000933 != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten; turn 1: answer not in zh
- `r037` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten
- `r038` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r039` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r040` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:milk; turn 1: answer does not name en:peanuts; turn 1: answer not in zh
- `r041` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:milk
- `r042` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r043` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r044` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:milk
- `r045` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r046` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:eggs; turn 1: answer does not name en:milk
- `r047` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r048` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:milk; turn 1: answer not in zh
- `r049` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:eggs; turn 1: answer does not name en:milk
- `r050` (real_label): turn 1: verdict NOT_FOUND != MAY_CONTAIN; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten; turn 1: answer does not name en:peanuts; turn 1: answer does not say 'may contain' / t
- `r051` (real_label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten; turn 1: answer does not name en:peanuts; turn 1: answer not in zh
- `r052` (real_label): turn 1: verdict NOT_FOUND != MAY_CONTAIN; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten; turn 1: answer does not name en:peanuts; turn 1: answer does not say 'may contain' / t
- `r053` (real_label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `r054` (real_label): turn 1: verdict NOT_FOUND != MAY_CONTAIN; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten; turn 1: answer does not say 'may contain' / traces
- `r055` (real_label): turn 1: verdict NOT_FOUND != MAY_CONTAIN; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:nuts; turn 1: answer does not name en:sesame-seeds; turn 1: answer does not say 'may contain' 
