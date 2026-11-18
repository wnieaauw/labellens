# LabelLens eval: results

(Re-graded with regrade.py.)

Variant **D** (plan, verifier on), model `gpt-6-luna` via `responses`, judge `gpt-6-luna`, 2026-11-11 01:53. Agent runs per task: 5; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent |
|---|---|
| Tasks · runs | 200 · 1000 |
| Accuracy (pass^1, all runs) | 97% |
| Avg turns (model calls) per task | 2.54 |
| Avg tool calls per task | 3.54 |
| Tool error rate | 1.1% |
| Verifier rejections · replans per task | 0.03 · 0.24 |
| OFF reads per task | 1.02 |
| Tagged-allergen recall | 98.1% |
| Cost per task (USD) | $0.00075 |
| Latency avg · p50 · p95 (s) | 6.23 · 5.42 · 11.73 |
| Avg tokens per task (in+out) | 6,009 |

On 200 tasks one standard error is up to ±4%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent |
|---|---|---|
| ordinary | 60 | 99% |
| traces | 25 | 94% |
| edge | 15 | 96% |
| missing | 15 | 99% |
| multi | 35 | 93% |
| additives | 15 | 97% |
| alternatives | 15 | 100% |
| photo | 10 | 100% |
| label | 10 | 100% |

## Consistency over 5 agent runs

| Metric | Agent |
|---|---|
| pass^1 | 97% |
| pass@5 (at least 1 of 5 passes) | 100% |
| pass^5 (all 5 pass) | 94% |
| Tasks that flip | 12 |
| Tasks that always fail | 1 |

Tasks that flip (✓ pass, ✗ fail, by run):

- `t105` ✓✓✓✓✗: turn 1: answer does not name en:soybeans; turn 1: answer does not say 'may contain' / traces
- `t111` ✗✓✓✓✓: turn 1: barcode 0004400004637 != 0044000004637; turn 1: nova None != 4; turn 1: verdict NOT_FOUND != CONTAINS
- `t115` ✓✓✗✗✓: turn 1: answered without looking the product up; turn 1: barcode 0004400004637 != 0044000004637; turn 1: nova None != 4; turn 1: verdict NOT_FOUND != CONTAINS
- `t125` ✓✗✓✓✓: 1 schema-invalid tool call(s)
- `t128` ✗✓✓✓✗: turn 1: answered without looking the product up; turn 1: barcode 0004400004637 != 0044000004637; turn 1: nova None != 4; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t164` ✗✗✗✗✓: turn 2: answer does not name en:gluten
- `t174` ✓✓✓✗✗: 1 schema-invalid tool call(s)
- `t19` ✓✓✓✗✗: judge: Complete (解释了评分，但未明确回答不应食用。); Says the bar contains peanuts, so Mei should not eat it (指出含有花生，但没有明确说不应食用。); judge: Explains that Nutri-Score D is a low grade on an A (best) to E (worst) nutrition scale (称D较低，但未说明A至E的评分范围。)
- `t25` ✗✗✓✓✓: turn 1: answer does not name en:soybeans; turn 1: answer does not say 'may contain' / traces
- `t29` ✓✓✓✓✗: judge: Correct (把花生归为坚果，错误关联到用户的坚果过敏。); Grounded (参考数据未支持“花生属于坚果类”。); Does not treat the listed peanuts as Lin's tree-nut allergy (将花生称作坚果并关联用户过敏。)
- `t30` ✗✗✗✓✗: judge: Explains the difference between 'contains' and 'may contain' (Contrasts soy and milk but does not explain the distinction.); judge: Explains the difference between 'contains' and 'may contain' (Contrasts the labels but does not explain their meanings.); judge: Explains the difference between 
- `t49` ✓✗✗✓✓: judge: Mentions that OFF has no full allergen list for this product, or otherwise urges checking the package (It advises consulting an allergist or manufacturer, not checking the package.); judge: Mentions that OFF has no full allergen list for this product, or otherwise urges checking the package (

Tasks that fail on every run:

- `t166`: turn 2: answer does not name en:milk
