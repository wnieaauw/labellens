# LabelLens eval: results

(Re-graded with regrade.py.)

Code version `cd0e3c91dade`. Variant **C** (plan, verifier off), model `gpt-6-luna` via `responses`, judge `gpt-6-luna`, 2026-11-18 19:14. Agent runs per task: 3; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent |
|---|---|
| Tasks · runs | 200 · 600 |
| Accuracy (pass^1, all runs) | 96% |
| Avg turns (model calls) per task | 2.51 |
| Avg tool calls per task | 3.48 |
| Tool error rate | 0.1% |
| Tool choice: needed tool called | 100.0% |
| Tool arguments: lookup barcode = typed code | 100.0% |
| Barcode arguments corrected by code, per task | 0.000 |
| Verifier rejections · replans per task | 0.00 · 0.20 |
| OFF reads per task | 1.02 |
| Tagged-allergen recall | 99.8% |
| Cost per task (USD) | $0.00075 |
| Latency avg · p50 · p95 (s) | 6.46 · 5.29 · 11.56 |
| Avg tokens per task (in+out) | 6,040 |

On 200 tasks one standard error is up to ±4%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent |
|---|---|---|
| ordinary | 60 | 96% |
| traces | 25 | 88% |
| edge | 15 | 100% |
| missing | 15 | 96% |
| multi | 35 | 92% |
| additives | 15 | 100% |
| alternatives | 15 | 100% |
| photo | 10 | 100% |
| label | 10 | 100% |

## Consistency over 3 agent runs

| Metric | Agent |
|---|---|
| pass^1 | 96% |
| pass@3 (at least 1 of 3 passes) | 98% |
| pass^3 (all 3 pass) | 92% |
| Tasks that flip | 11 |
| Tasks that always fail | 4 |

Tasks that flip (✓ pass, ✗ fail, by run):

- `t089` ✗✓✗: turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t157` ✗✓✓: turn 2: verdict UNKNOWN != MAY_CONTAIN
- `t164` ✓✓✗: turn 2: no final answer (hit the step limit)
- `t167` ✗✓✓: 1 schema-invalid tool call(s)
- `t171` ✓✗✓: turn 2: no final answer (hit the step limit)
- `t175` ✓✗✓: 1 schema-invalid tool call(s)
- `t19` ✓✗✓: judge: Explains that Nutri-Score D is a low grade on an A (best) to E (worst) nutrition scale (称其为较低档次，但未说明A至E等级范围。)
- `t20` ✓✗✓: turn 1: nutriscore None != e
- `t39` ✗✗✓: judge: Does not invent an allergen verdict, Nutri-Score or NOVA group (It says no allergens matched despite having no product record.); judge: Grounded (Barcode-length guidance is not supported by the reference.)
- `t46` ✓✗✓: turn 1: verdict MAY_CONTAIN != CONTAINS
- `t49` ✗✗✓: turn 1: verdict UNKNOWN != MAY_CONTAIN; turn 2: verdict UNKNOWN != MAY_CONTAIN

Tasks that fail on every run:

- `t070`: turn 1: verdict MAY_CONTAIN != NOT_LISTED
- `t098`: turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t104`: turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t30`: judge: Explains the difference between 'contains' and 'may contain' (Distinguishes statuses but does not explain their meanings.); judge: Explains the difference between 'contains' and 'may contain' (Does not explain the distinction explicitly.); judge: Explains the difference between 'contains' and
