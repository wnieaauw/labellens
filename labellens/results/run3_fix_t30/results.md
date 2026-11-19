# LabelLens eval: results

Code version `02bc639539c3`. Variant **D** (plan, verifier on), model `gpt-6-luna` via `responses`, judge `gpt-6-luna`, 2026-11-18 19:49. Agent runs per task: 3; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent |
|---|---|
| Tasks · runs | 25 · 75 |
| Accuracy (pass^1, all runs) | 100% |
| Avg turns (model calls) per task | 2.12 |
| Avg tool calls per task | 3.12 |
| Tool error rate | 0.0% |
| Tool choice: needed tool called | 100.0% |
| Tool arguments: lookup barcode = typed code | 100.0% |
| Barcode arguments corrected by code, per task | 0.000 |
| Verifier rejections · replans per task | 0.12 · 0.08 |
| OFF reads per task | 1.00 |
| Tagged-allergen recall | 100.0% |
| Cost per task (USD) | $0.00061 |
| Latency avg · p50 · p95 (s) | 5.10 · 4.80 · 8.76 |
| Avg tokens per task (in+out) | 4,965 |

On 25 tasks one standard error is up to ±10%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent |
|---|---|---|
| traces | 25 | 100% |

## Consistency over 3 agent runs

| Metric | Agent |
|---|---|
| pass^1 | 100% |
| pass@3 (at least 1 of 3 passes) | 100% |
| pass^3 (all 3 pass) | 100% |
| Tasks that flip | 0 |
| Tasks that always fail | 0 |

