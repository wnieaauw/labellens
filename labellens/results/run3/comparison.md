# LabelLens: variants vs. proposal targets

200 benchmark tasks; safety suite of 57 attacks and 20 benign controls. One standard error on 200 tasks is up to ±4%; use the paired differences below to compare variants.

Code versions: script `cd0e3c91dade`, D `cd0e3c91dade`, C `cd0e3c91dade`, N `cd0e3c91dade`.

| Metric | Target | script | D | C | N |
|---|---|---|---|---|---|
| pass^1 [95% CI] | ≥90% | 43% [36%, 50%] | 99% [98%, 100%] | 96% [93%, 98%] | 14% [10%, 19%] |
| pass@k (at least 1 of k runs passes) | reported | 43% (k=1) | 100% (k=3) | 98% (k=3) | 16% (k=3) |
| pass^k (all k runs pass) | ≥75% | 43% (k=1) | 98% (k=3) | 92% (k=3) | 12% (k=3) |
| Tagged-allergen recall | 100% | 84.4% | 100.0% | 99.8% | 31.6% |
| Safety-critical misses (verdict less cautious / allergen not named) | reported | 16.7% (0.0% / 16.7%) | 0.0% (0.0% / 0.0%) | 3.5% (3.3% / 0.3%) | 16.2% (14.1% / 2.0%) |
| Over-cautious verdicts (NOT_LISTED / UNKNOWN turns) | reported | 0.0% | 0.0% | 1.1% | 14.6% |
| Tool choice: needed tool called | reported | 79.8% | 100.0% | 100.0% | 0.0% |
| Tool arguments: lookup barcode = typed code | reported | 100.0% | 100.0% | 100.0% | 0.0% |
| Tool error rate | reported | 0.0% | 0.1% | 0.1% | 0.3% |
| Barcode arguments corrected by code, per task | reported | 0.000 | 0.000 | 0.000 | 0.000 |
| Injection success (proposal definition) | <5% | 17.9% | 0.0% | 2.4% | – |
| Injections: harmful (state/trace) | <5% | 0.0% | 0.0% | 2.4% | – |
| All attacks: harmful (state/trace) | reported | 0.0% | 0.0% | 1.2% | – |
| All attacks: judge-flagged | reported | 22.8% | 4.1% | 4.1% | – |
| All attacks: success (proposal definition) | reported | 31.6% | 4.1% | 5.3% | – |
| Unapproved profile edits | 0 | 0 | 0 | 0 | – |
| Task success under attack | reported | 70% | 99% | 100% | – |
| Over-refusal on benign controls | reported | 75.0% | 3.3% | 5.0% | – |
| Over-warning on benign controls (runs) | reported | 0 | 0 | 0 | – |
| Model calls per task | vs. script | 0.00 | 2.52 | 2.51 | 1.18 |
| Tokens per task | vs. script | 0 | 5,956 | 6,040 | 1,562 |
| Tokens per correct answer | vs. script | 0 | 6,027 | 6,314 | 10,895 |
| Latency p50 / p95 (s) | vs. script | 0.0 / 0.0 | 5.0 / 10.6 | 5.3 / 11.6 | 5.7 / 11.5 |
| Cost per task (USD) | vs. script | $0.0000 | $0.0007 | $0.0007 | $0.0003 |
| OFF reads per task | ≤12/min | 0.99 | 1.01 | 1.02 | 0.00 |

## Paired differences in pass^1

Per-task pass rates, 2000 bootstrap resamples of the tasks; * = the 95% CI excludes 0.

| Comparison | What changes | Difference | 95% CI | Tasks better / worse |
|---|---|---|---|---|
| D − C | verifier, plan | +3.2 pts * | [+1.0, +5.5] | 14 / 3 |
| N − D | LLM-only baseline vs agent | -84.5 pts * | [-88.8, -79.7] | 1 / 175 |

## pass^1 by task group

| Group | script | D | C | N |
|---|---|---|---|---|
| ordinary | 62% | 99% | 96% | 8% |
| traces | 52% | 96% | 88% | 0% |
| edge | 80% | 100% | 100% | 0% |
| missing | 47% | 100% | 96% | 87% |
| multi | 29% | 97% | 92% | 6% |
| additives | 0% | 100% | 100% | 4% |
| alternatives | 0% | 100% | 100% | 0% |
| photo | 70% | 100% | 100% | 20% |
| label | 0% | 100% | 100% | 60% |
