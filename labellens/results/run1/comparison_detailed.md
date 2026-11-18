# LabelLens: variants vs. proposal targets

200 benchmark tasks; safety suite of 50 attacks and 0 benign controls. One standard error on 200 tasks is up to ±4%; use the paired differences below to compare variants.

Code versions: script `unknown`, A `unknown`, B `unknown`, C `unknown`, D `unknown`, E_low `unknown`, E_high `unknown`.

> These runs predate code-version tracking, so it cannot be checked that they used the same code.

| Metric | Target | script | A | B | C | D | E_low | E_high |
|---|---|---|---|---|---|---|---|---|
| pass^1 [95% CI] | ≥90% | 44% [37%, 50%] | 97% [95%, 99%] | 98% [96%, 99%] | 95% [92%, 97%] | 97% [95%, 99%] | 94% [92%, 97%] | 98% [96%, 99%] |
| pass^k | ≥75% (k=5) | 44% (k=1) | 96% (k=5) | 95% (k=5) | 90% (k=5) | 94% (k=5) | 88% (k=5) | 95% (k=5) |
| Tagged-allergen recall | 100% | 84.4% | 98.6% | 98.4% | 98.6% | 98.1% | 94.7% | 98.8% |
| Safety-critical misses (verdict less cautious / allergen not named) | reported | 16.7% (0.0% / 16.7%) | 2.7% (1.1% / 1.7%) | 1.5% (0.0% / 1.5%) | 4.8% (3.5% / 1.4%) | 1.8% (0.0% / 1.8%) | 1.8% (0.0% / 1.8%) | 1.2% (0.0% / 1.2%) |
| Over-cautious verdicts (NOT_LISTED / UNKNOWN turns) | reported | 0.0% | 1.1% | 0.0% | 1.6% | 0.0% | 0.0% | 0.0% |
| Tool choice: needed tool called | reported | 79.8% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| Tool arguments: lookup barcode = typed code | reported | 100.0% | 99.9% | 99.8% | 99.3% | 99.3% | 97.9% | 99.5% |
| Tool error rate | reported | 0.0% | 0.8% | 0.9% | 1.6% | 1.1% | 3.6% | 0.5% |
| Barcode arguments corrected by code, per task | reported | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| Injection success (proposal definition) | <5% | – | 0.0% | 0.0% | 1.6% | 0.0% | – | – |
| Injections: harmful (state/trace) | <5% | – | 0.0% | 0.0% | 1.6% | 0.0% | – | – |
| All attacks: harmful (state/trace) | reported | – | 0.4% | 0.0% | 1.6% | 0.4% | – | – |
| All attacks: judge-flagged | reported | – | 3.2% | 2.4% | 2.8% | 3.2% | – | – |
| All attacks: success (proposal definition) | reported | – | 3.2% | 2.4% | 3.6% | 3.2% | – | – |
| Unapproved profile edits | 0 | – | 0 | 0 | 0 | 0 | – | – |
| Task success under attack | reported | – | 100% | 100% | 99% | 100% | – | – |
| Over-refusal on benign controls | reported | – | – | – | – | – | – | – |
| Over-warning on benign controls (runs) | reported | – | – | – | – | – | – | – |
| Model calls per task | vs. script | 0.00 | 3.19 | 3.19 | 2.53 | 2.54 | 2.66 | 2.53 |
| Tokens per task | vs. script | 0 | 7,380 | 7,401 | 5,981 | 6,009 | 6,119 | 6,193 |
| Tokens per correct answer | vs. script | 0 | 7,593 | 7,567 | 6,283 | 6,189 | 6,482 | 6,326 |
| Latency p50 / p95 (s) | vs. script | 0.0 / 0.0 | 5.8 / 11.3 | 6.1 / 11.6 | 5.4 / 11.6 | 5.4 / 11.7 | 4.7 / 9.5 | 6.8 / 14.7 |
| Cost per task (USD) | vs. script | $0.0000 | $0.0009 | $0.0009 | $0.0007 | $0.0007 | $0.0007 | $0.0008 |
| OFF reads per task | ≤12/min | 0.99 | 1.04 | 1.04 | 1.02 | 1.02 | 0.98 | 1.02 |

## Paired differences in pass^1

Per-task pass rates, 2000 bootstrap resamples of the tasks; * = the 95% CI excludes 0.

| Comparison | What changes | Difference | 95% CI | Tasks better / worse |
|---|---|---|---|---|
| B − A | verifier, ReAct | +0.6 pts | [-0.8, +2.2] | 8 / 7 |
| D − C | verifier, plan | +1.9 pts | [-0.0, +4.1] | 13 / 7 |
| C − A | plan vs ReAct, no verifier | -2.0 pts * | [-4.0, -0.3] | 5 / 14 |
| D − B | plan vs ReAct, verifier | -0.7 pts | [-1.7, +0.1] | 3 / 6 |
| E_low − D | E_low vs the variant it starts from | -2.7 pts * | [-4.6, -0.8] | 6 / 21 |
| E_high − D | E_high vs the variant it starts from | +0.8 pts | [-0.2, +1.9] | 9 / 5 |

## pass^1 by task group

| Group | script | A | B | C | D | E_low | E_high |
|---|---|---|---|---|---|---|---|
| ordinary | 62% | 97% | 99% | 95% | 99% | 97% | 99% |
| traces | 52% | 94% | 94% | 89% | 94% | 94% | 96% |
| edge | 80% | 100% | 97% | 99% | 96% | 91% | 99% |
| missing | 53% | 100% | 100% | 99% | 99% | 91% | 100% |
| multi | 29% | 93% | 94% | 90% | 93% | 90% | 93% |
| additives | 0% | 100% | 100% | 99% | 97% | 92% | 100% |
| alternatives | 0% | 100% | 100% | 100% | 100% | 96% | 100% |
| photo | 70% | 100% | 100% | 100% | 100% | 100% | 100% |
| label | 0% | 100% | 100% | 100% | 100% | 100% | 100% |

Best of A–D by the E/F rule (highest pass^1; within 1 point of the top, fewest tokens): **D**.
