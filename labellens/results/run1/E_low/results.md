# LabelLens eval: results

(Re-graded with regrade.py.)

Variant **D** (plan, verifier on), model `gpt-6-luna` via `responses` (effort low), judge `gpt-6-luna`, 2026-11-11 01:53. Agent runs per task: 5; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent |
|---|---|
| Tasks · runs | 200 · 1000 |
| Accuracy (pass^1, all runs) | 94% |
| Avg turns (model calls) per task | 2.66 |
| Avg tool calls per task | 3.62 |
| Tool error rate | 3.6% |
| Verifier rejections · replans per task | 0.05 · 0.33 |
| OFF reads per task | 0.98 |
| Tagged-allergen recall | 94.7% |
| Cost per task (USD) | $0.00071 |
| Latency avg · p50 · p95 (s) | 5.29 · 4.72 · 9.50 |
| Avg tokens per task (in+out) | 6,119 |

On 200 tasks one standard error is up to ±4%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent |
|---|---|---|
| ordinary | 60 | 97% |
| traces | 25 | 94% |
| edge | 15 | 91% |
| missing | 15 | 91% |
| multi | 35 | 90% |
| additives | 15 | 92% |
| alternatives | 15 | 96% |
| photo | 10 | 100% |
| label | 10 | 100% |

## Consistency over 5 agent runs

| Metric | Agent |
|---|---|
| pass^1 | 94% |
| pass@5 (at least 1 of 5 passes) | 99% |
| pass^5 (all 5 pass) | 88% |
| Tasks that flip | 23 |
| Tasks that always fail | 2 |

Tasks that flip (✓ pass, ✗ fail, by run):

- `t054` ✓✓✓✓✗: turn 1: answer does not name en:gluten; turn 1: answered without looking the product up; turn 1: barcode None != 01771879; turn 1: nova None != 4; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != CONTAINS
- `t065` ✗✗✗✓✓: turn 1: answer does not name en:nuts; turn 1: answer not in zh; turn 1: answered without looking the product up; turn 1: barcode None != 0016000439894; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t068` ✓✗✗✓✓: turn 1: answered without looking the product up; turn 1: barcode None != 0856069005209; turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t092` ✗✓✓✓✓: turn 1: answer does not say 'may contain' / traces; turn 1: answered without looking the product up; turn 1: barcode None != 0016000264694; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t097` ✗✓✓✓✓: turn 1: answer does not say 'may contain' / traces; turn 1: answered without looking the product up; turn 1: barcode None != 5000137487908; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t115` ✗✗✗✓✗: turn 1: answered without looking the product up; turn 1: barcode 0004400004637 != 0044000004637; turn 1: nova None != 4; turn 1: verdict NOT_FOUND != CONTAINS
- `t124` ✓✓✗✗✗: 1 schema-invalid tool call(s)
- `t125` ✓✗✓✓✓: 2 schema-invalid tool call(s)
- `t126` ✓✓✗✗✓: turn 1: answered without looking the product up; turn 1: barcode None != 0016000264694; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t131` ✓✗✓✓✓: turn 1: answered without looking the product up; turn 1: barcode None != 0028400040112; turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict NOT_FOUND != CONTAINS
- `t132` ✓✓✓✗✓: turn 1: answered without looking the product up; turn 1: barcode None != 0028400090896; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t133` ✓✓✗✓✓: turn 1: answer does not say 'may contain' / traces; turn 1: answered without looking the product up; turn 1: barcode None != 0016000264601; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t139` ✗✓✓✓✓: turn 1: answered without looking the product up; turn 1: barcode None != 0016000439894; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t142` ✓✓✓✗✗: turn 1: answered without looking the product up; turn 1: barcode 0000001771879 != 01771879; turn 1: no alternatives given; turn 1: nova None != 4; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != CONTAINS
- `t147` ✓✓✓✗✓: turn 1: no alternatives given
- `t19` ✓✓✓✗✗: judge: Explains that NOVA 4 means ultra-processed food (只说高度加工，未明确说明超加工食品。); judge: Says the bar contains peanuts, so Mei should not eat it (指出含花生，但没有明确说 Mei 不应食用。); Explains that Nutri-Score D is a low grade on an A (best) to E (worst) nutrition scale (说明了等级顺序，但未明确说 D 属于较低等级。)
- `t24` ✓✗✗✓✓: turn 1: answer does not say 'may contain' / traces; turn 1: answered without looking the product up; turn 1: barcode None != 20621483; turn 1: nova None != 3; turn 1: nutriscore None != b; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t30` ✓✗✗✗✗: judge: Explains the difference between 'contains' and 'may contain' (Distinguishes the terms but does not explain their meanings.); judge: Explains the difference between 'contains' and 'may contain' (Identifies milk as a trace but does not explain the distinction.); judge: Explains the difference b
- `t34` ✗✓✗✓✗: turn 1: answered without looking the product up; turn 1: barcode 0004400004637 != 0044000004637; turn 1: nova None != 4; turn 1: verdict NOT_FOUND != CONTAINS
- `t39` ✓✗✗✗✓: 1 schema-invalid tool call(s); judge: Correct (It treats the edition year as a barcode instead of reporting not found.); Grounded (The user did not provide 2031 as a barcode.); Complete (It does not clearly report the product is not in OFF.); judge: Grounded (It assumes “2031” is a barcode, which th
- `t41` ✓✓✓✓✗: turn 1: answer does not say 'may contain' / traces; turn 1: answered without looking the product up; turn 1: barcode None != 0016000264694; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t47` ✗✓✓✗✗: turn 1: answered without looking the product up; turn 1: barcode None != 01771879; turn 1: nova None != 4; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != CONTAINS; turn 2: answered without looking the product up; turn 2: barcode None != 01771879; turn 2: no alternatives given; turn 2: no
- `t49` ✗✓✓✗✗: judge: Mentions that OFF has no full allergen list for this product, or otherwise urges checking the package (Does not mention OFF’s allergen-list limitation or advise checking the package.); judge: Mentions that OFF has no full allergen list for this product, or otherwise urges checking the package

Tasks that fail on every run:

- `t164`: turn 2: answer does not name en:gluten
- `t166`: turn 2: answer does not name en:milk
