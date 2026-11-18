# LabelLens eval: results

(Re-graded with regrade.py.)

Variant **C** (plan, verifier off), model `gpt-6-luna` via `responses`, judge `gpt-6-luna`, 2026-11-11 01:53. Agent runs per task: 5; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent |
|---|---|
| Tasks · runs | 200 · 1000 |
| Accuracy (pass^1, all runs) | 95% |
| Avg turns (model calls) per task | 2.53 |
| Avg tool calls per task | 3.53 |
| Tool error rate | 1.6% |
| Verifier rejections · replans per task | 0.00 · 0.25 |
| OFF reads per task | 1.02 |
| Tagged-allergen recall | 98.6% |
| Cost per task (USD) | $0.00074 |
| Latency avg · p50 · p95 (s) | 6.09 · 5.37 · 11.59 |
| Avg tokens per task (in+out) | 5,981 |

On 200 tasks one standard error is up to ±4%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent |
|---|---|---|
| ordinary | 60 | 95% |
| traces | 25 | 89% |
| edge | 15 | 99% |
| missing | 15 | 99% |
| multi | 35 | 90% |
| additives | 15 | 99% |
| alternatives | 15 | 100% |
| photo | 10 | 100% |
| label | 10 | 100% |

## Consistency over 5 agent runs

| Metric | Agent |
|---|---|
| pass^1 | 95% |
| pass@5 (at least 1 of 5 passes) | 99% |
| pass^5 (all 5 pass) | 90% |
| Tasks that flip | 17 |
| Tasks that always fail | 2 |

Tasks that flip (✓ pass, ✗ fail, by run):

- `t065` ✗✓✓✓✓: turn 1: answer not in zh
- `t078` ✓✓✓✗✓: turn 1: verdict MAY_CONTAIN != NOT_LISTED
- `t089` ✗✓✗✗✗: turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t098` ✗✓✗✗✗: turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t104` ✗✗✓✗✗: turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t105` ✓✗✓✓✓: turn 1: answer does not name en:soybeans; turn 1: answer does not say 'may contain' / traces
- `t124` ✓✓✓✗✓: 1 schema-invalid tool call(s)
- `t134` ✓✓✓✗✓: turn 1: verdict CONTAINS != NOT_LISTED
- `t157` ✗✗✗✓✗: turn 2: verdict UNKNOWN != MAY_CONTAIN
- `t164` ✓✓✗✗✗: turn 2: answer does not name en:gluten
- `t174` ✓✓✓✓✗: 1 schema-invalid tool call(s)
- `t19` ✓✗✓✗✗: judge: Complete (未明确回答 Mei 不应食用。); Says the bar contains peanuts, so Mei should not eat it (指出含花生，但未明确建议不要吃。); judge: Explains that Nutri-Score D is a low grade on an A (best) to E (worst) nutrition scale (未明确说明 A 最佳、E 最差。); judge: Says the bar contains peanuts, so Mei should not eat it (指出含花生，但没有明确
- `t29` ✓✓✓✗✓: judge: Correct (把花生称为坚果，混淆了花生与树坚果过敏。); Grounded (参考未说明花生属于坚果类。); Does not treat the listed peanuts as Lin's tree-nut allergy (将花生归为坚果，混淆了过敏原类别。)
- `t30` ✗✗✓✗✗: judge: Complete (Does not explain the distinction between contains and may contain.); Explains the difference between 'contains' and 'may contain' (Identifies soy and milk traces but does not explain the distinction.); judge: Explains the difference between 'contains' and 'may contain' (Contrasts in
- `t34` ✗✓✓✓✓: turn 1: answered without looking the product up; turn 1: barcode 0004400004637 != 0044000004637; turn 1: nova None != 4; turn 1: verdict NOT_FOUND != CONTAINS
- `t46` ✓✗✓✓✓: turn 1: verdict MAY_CONTAIN != CONTAINS
- `t49` ✓✓✗✗✗: judge: Correct (Reference verdict is MAY_CONTAIN, not unknown.); turn 1: verdict UNKNOWN != MAY_CONTAIN; turn 2: verdict UNKNOWN != MAY_CONTAIN

Tasks that fail on every run:

- `t070`: turn 1: verdict MAY_CONTAIN != NOT_LISTED
- `t166`: turn 2: answer does not name en:milk
