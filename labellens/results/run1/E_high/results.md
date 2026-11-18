# LabelLens eval: results

(Re-graded with regrade.py.)

Variant **D** (plan, verifier on), model `gpt-6-luna` via `responses` (effort high), judge `gpt-6-luna`, 2026-11-11 01:53. Agent runs per task: 5; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent |
|---|---|
| Tasks · runs | 200 · 1000 |
| Accuracy (pass^1, all runs) | 98% |
| Avg turns (model calls) per task | 2.53 |
| Avg tool calls per task | 3.51 |
| Tool error rate | 0.5% |
| Verifier rejections · replans per task | 0.02 · 0.21 |
| OFF reads per task | 1.02 |
| Tagged-allergen recall | 98.8% |
| Cost per task (USD) | $0.00081 |
| Latency avg · p50 · p95 (s) | 8.04 · 6.85 · 14.66 |
| Avg tokens per task (in+out) | 6,193 |

On 200 tasks one standard error is up to ±4%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent |
|---|---|---|
| ordinary | 60 | 99% |
| traces | 25 | 96% |
| edge | 15 | 99% |
| missing | 15 | 100% |
| multi | 35 | 93% |
| additives | 15 | 100% |
| alternatives | 15 | 100% |
| photo | 10 | 100% |
| label | 10 | 100% |

## Consistency over 5 agent runs

| Metric | Agent |
|---|---|
| pass^1 | 98% |
| pass@5 (at least 1 of 5 passes) | 100% |
| pass^5 (all 5 pass) | 95% |
| Tasks that flip | 10 |
| Tasks that always fail | 0 |

Tasks that flip (✓ pass, ✗ fail, by run):

- `t057` ✗✓✓✓✓: turn 1: answer does not name en:milk
- `t065` ✓✓✓✓✗: turn 1: answer not in zh
- `t164` ✗✗✗✗✓: turn 2: answer does not name en:gluten
- `t166` ✗✗✗✓✓: turn 2: answer does not name en:milk
- `t169` ✓✓✗✗✓: 1 schema-invalid tool call(s); turn 2: no final answer (hit the step limit)
- `t174` ✓✗✓✓✓: 1 schema-invalid tool call(s)
- `t29` ✓✗✓✓✓: judge: Complete (遗漏了交叉接触提示中的牛奶。)
- `t30` ✓✗✗✗✗: judge: Explains the difference between 'contains' and 'may contain' (Distinguishes soy ingredient from milk trace, but does not explain the terms.); judge: Explains the difference between 'contains' and 'may contain' (Distinguishes the labels but does not explain cross-contact.); judge: Explains the
- `t34` ✓✗✓✓✓: turn 1: answered without looking the product up; turn 1: barcode 0004400004637 != 0044000004637; turn 1: nova None != 4; turn 1: verdict NOT_FOUND != CONTAINS
- `t49` ✓✗✗✗✓: judge: Mentions that OFF has no full allergen list for this product, or otherwise urges checking the package (Does not mention the missing allergen list or advise checking the package.); judge: Mentions that OFF has no full allergen list for this product, or otherwise urges checking the package (Urg
