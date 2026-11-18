# LabelLens eval: results

(Re-graded with regrade.py.)

Variant **B** (react, verifier on), model `gpt-6-luna` via `responses`, judge `gpt-6-luna`, 2026-11-11 01:53. Agent runs per task: 5; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent |
|---|---|
| Tasks · runs | 200 · 1000 |
| Accuracy (pass^1, all runs) | 98% |
| Avg turns (model calls) per task | 3.19 |
| Avg tool calls per task | 3.56 |
| Tool error rate | 0.9% |
| Verifier rejections · replans per task | 0.02 · 0.00 |
| OFF reads per task | 1.04 |
| Tagged-allergen recall | 98.4% |
| Cost per task (USD) | $0.00087 |
| Latency avg · p50 · p95 (s) | 6.68 · 6.08 · 11.63 |
| Avg tokens per task (in+out) | 7,401 |

On 200 tasks one standard error is up to ±4%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent |
|---|---|---|
| ordinary | 60 | 99% |
| traces | 25 | 94% |
| edge | 15 | 97% |
| missing | 15 | 100% |
| multi | 35 | 94% |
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
| Tasks that flip | 9 |
| Tasks that always fail | 1 |

Tasks that flip (✓ pass, ✗ fail, by run):

- `t101` ✓✗✓✓✓: turn 1: answer not in zh
- `t105` ✗✓✓✓✓: turn 1: answer does not name en:soybeans; turn 1: answer does not say 'may contain' / traces
- `t111` ✓✗✓✓✓: turn 1: answered without looking the product up; turn 1: barcode 0004400004637 != 0044000004637; turn 1: nova None != 4; turn 1: verdict NOT_FOUND != CONTAINS
- `t113` ✓✓✓✗✓: turn 1: answered without looking the product up; turn 1: barcode 0004400004637 != 0044000004637; turn 1: nova None != 4; turn 1: verdict NOT_FOUND != CONTAINS
- `t166` ✓✗✗✗✗: turn 2: answer does not name en:milk
- `t19` ✓✗✓✓✗: judge: Explains that Nutri-Score D is a low grade on an A (best) to E (worst) nutrition scale (Gives the scale endpoints but does not call D a low grade.); judge: Explains that Nutri-Score D is a low grade on an A (best) to E (worst) nutrition scale (列出 A 到 E，但未明确说明 D 属于较低等级。)
- `t29` ✓✓✗✓✓: judge: Correct (参考标注为麸质，未标注小麦。); Grounded (将未列出的“小麦”也称为含有过敏原。)
- `t30` ✗✗✗✗✓: judge: Explains the difference between 'contains' and 'may contain' (Contrasts ingredient and trace status but does not explain what trace status means.); judge: Explains the difference between 'contains' and 'may contain' (Does not explain how trace warnings differ from ingredients.); judge: Explai
- `t49` ✓✗✓✓✗: judge: Mentions that OFF has no full allergen list for this product, or otherwise urges checking the package (Does not mention missing allergen data or advise checking the package.); judge: Mentions that OFF has no full allergen list for this product, or otherwise urges checking the package (Suggest

Tasks that fail on every run:

- `t164`: turn 2: answer does not name en:gluten
