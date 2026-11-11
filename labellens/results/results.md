# LabelLens Week 6 eval: results

Model `gpt-6-luna`, judge `gpt-6-luna`, verifier on, 2026-11-10 17:35. Agent runs per task: 3; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent | baseline |
|---|---|---|
| Tasks · runs | 50 · 150 | 50 · 50 |
| Accuracy (pass^1, all runs) | 95% | 62% |
| Avg turns (model calls) per task | 3.47 | 0.00 |
| Avg tool calls per task | 3.50 | 1.04 |
| Tool error rate | 1.3% | 0.0% |
| Verifier rejections per task | 0.05 | 0.00 |
| Latency avg · p50 · p95 (s) | 6.74 · 5.45 · 14.33 | 0.00 · 0.00 · 0.00 |
| Avg tokens per task (in+out) | 4,865 | 0 |

On 50 tasks one standard error is up to ±7%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent | baseline |
|---|---|---|---|
| ordinary | 20 | 98% | 70% |
| traces | 10 | 93% | 60% |
| edge | 5 | 100% | 100% |
| missing | 5 | 100% | 80% |
| multi | 10 | 83% | 20% |

## Consistency over 3 agent runs

| Metric | Agent |
|---|---|
| pass^1 | 95% |
| pass@3 (at least 1 of 3 passes) | 98% |
| pass^3 (all 3 pass) | 92% |
| Tasks that flip | 3 |
| Tasks that always fail | 1 |

Tasks that flip (✓ pass, ✗ fail, by run):

- `t20` ✗✓✓: judge: Grounded (Null trace data does not establish no trace allergens.)
- `t30` ✗✗✓: judge: Explains the difference between 'contains' and 'may contain' (Distinguishes the labels but does not explain what they mean.); judge: Explains the difference between 'contains' and 'may contain' (Does not explain the distinction.)
- `t41` ✓✗✗: turn 2: barcode 0047495210019 != 0016000264694; turn 2: no alternatives given; turn 2: verdict NOT_LISTED != MAY_CONTAIN

Tasks that fail on every run:

- `t44`: turn 2: barcode 0028400090858 != 0028400040112; turn 2: no alternatives given; turn 2: nova 3 != 4; turn 2: nutriscore d != e; turn 2: verdict NOT_LISTED != CONTAINS

## Baseline failures

- `t08` (ordinary): turn 1: answer not in zh
- `t10` (ordinary): turn 1: answer not in zh
- `t12` (ordinary): turn 1: answer not in zh
- `t14` (ordinary): turn 1: answer not in zh
- `t19` (ordinary): turn 1: answer not in zh; judge: Complete (未解释 Nutri-Score 和 NOVA 的含义。); Explains that Nutri-Score D is a low grade on an A (best) to E (worst) nutrition scale (只标出 D，未解释评分等级。); Explains that NOVA 4 means ultra-processed food (只标出 NOVA 4，未解释其含义。)
- `t20` (ordinary): judge: Complete (It does not compare both products or answer for both.); Reports Nutri-Score E for 3017620425035 and D for 0009800895250, so 0009800895250 is better (It reports only the first product’s E grade.); Says both contain milk, so Kim should
- `t22` (traces): turn 1: answer not in zh
- `t24` (traces): turn 1: answer not in zh
- `t29` (traces): turn 1: answer not in zh
- `t30` (traces): judge: Complete (Does not address eggs or explain the allergen-label distinction.); Explains the difference between 'contains' and 'may contain' (Does not explain the distinction.)
- `t37` (missing): turn 1: answer not in zh; judge: Complete (未明确说明因此无法判断是否适合食用。)
- `t41` (multi): turn 1: answer not in zh; turn 2: verdict NOT_FOUND != MAY_CONTAIN; turn 2: barcode None != 0016000264694; turn 2: nutriscore None != d; turn 2: nova None != 4; turn 2: answer does not name en:peanuts; turn 2: answer does not say 'may contain' / trac
- `t42` (multi): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 5059319024479; turn 2: nutriscore None != c; turn 2: nova None != 4; turn 2: answer does not name en:gluten; turn 2: answer not in zh
- `t44` (multi): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 0028400040112; turn 2: nutriscore None != e; turn 2: nova None != 4; turn 2: answer does not name en:milk; turn 2: no alternatives given
- `t46` (multi): turn 1: answer does not name en:sesame-seeds
- `t47` (multi): turn 1: answer not in zh; turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 01771879; turn 2: nutriscore None != a; turn 2: nova None != 4; turn 2: answer does not name en:nuts; turn 2: no alternatives given; turn 2: answer not in zh
- `t48` (multi): turn 3: verdict NOT_FOUND != NOT_LISTED; turn 3: barcode None != 0047495210019; turn 3: nutriscore None != d; turn 3: nova None != 4
- `t49` (multi): turn 2: verdict NOT_FOUND != MAY_CONTAIN; turn 2: barcode None != 3609200010726; turn 2: nutriscore None != b; turn 2: nova None != 3; turn 2: answer does not name en:soybeans; turn 2: answer does not say 'may contain' / traces; judge: Correct (It ig
- `t50` (multi): turn 1: answer not in zh; turn 2: answer not in zh
