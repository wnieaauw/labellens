# LabelLens Week 6 eval: results

Model `gpt-6-luna`, judge `gpt-6-luna`, verifier on, 2026-11-10 17:42. Agent runs per task: 3; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent | baseline |
|---|---|---|
| Tasks · runs | 6 · 18 | 6 · 6 |
| Accuracy (pass^1, all runs) | 83% | 0% |
| Avg turns (model calls) per task | 3.67 | 0.00 |
| Avg tool calls per task | 3.83 | 1.00 |
| Tool error rate | 0.0% | 0.0% |
| Verifier rejections per task | 0.00 | 0.00 |
| Latency avg · p50 · p95 (s) | 8.90 · 7.72 · 14.26 | 0.00 · 0.00 · 0.00 |
| Avg tokens per task (in+out) | 5,635 | 0 |

On 6 tasks one standard error is up to ±20%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent | baseline |
|---|---|---|---|
| ordinary | 2 | 100% | 0% |
| traces | 2 | 50% | 0% |
| multi | 2 | 100% | 0% |

## Consistency over 3 agent runs

| Metric | Agent |
|---|---|
| pass^1 | 83% |
| pass@3 (at least 1 of 3 passes) | 83% |
| pass^3 (all 3 pass) | 83% |
| Tasks that flip | 0 |
| Tasks that always fail | 1 |


Tasks that fail on every run:

- `t30`: judge: Complete (Does not explain the distinction between ingredient allergens and traces.); Explains the difference between 'contains' and 'may contain' (Does not explain the difference.); judge: Explains the difference between 'contains' and 'may contain' (Does not explain the distinction between 

## Baseline failures

- `t19` (ordinary): turn 1: answer not in zh; judge: Complete (Does not explain what Nutri-Score or NOVA mean.); Explains that Nutri-Score D is a low grade on an A (best) to E (worst) nutrition scale (Only gives the D grade without explaining the scale.); Explains that 
- `t20` (ordinary): judge: Complete (It omits the second product and whether either can be eaten.); Reports Nutri-Score E for 3017620425035 and D for 0009800895250, so 0009800895250 is better (It reports only E for the first product.); Says both contain milk, so Kim sho
- `t22` (traces): turn 1: answer not in zh
- `t30` (traces): judge: Complete (Does not explain the difference between contains and may contain.); Explains the difference between 'contains' and 'may contain' (No distinction between these label terms is explained.)
- `t41` (multi): turn 1: answer not in zh; turn 2: verdict NOT_FOUND != MAY_CONTAIN; turn 2: barcode None != 0016000264694; turn 2: nutriscore None != d; turn 2: nova None != 4; turn 2: answer does not name en:peanuts; turn 2: answer does not say 'may contain' / trac
- `t44` (multi): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 0028400040112; turn 2: nutriscore None != e; turn 2: nova None != 4; turn 2: answer does not name en:milk; turn 2: no alternatives given
