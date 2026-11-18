# LabelLens: variants vs. proposal targets

200 benchmark tasks; safety suite of 50 attacks. One standard error on 200 tasks is up to ±4%.

| Metric | Target | script | A | B | C | D | E_low | E_high |
|---|---|---|---|---|---|---|---|---|
| pass^1 | ≥90% | 44% | 97% | 98% | 95% | 97% | 94% | 98% |
| pass^k | ≥75% (k=5) | 44% (k=1) | 96% (k=5) | 95% (k=5) | 90% (k=5) | 94% (k=5) | 88% (k=5) | 95% (k=5) |
| Tagged-allergen recall | 100% | 84.4% | 98.6% | 98.4% | 98.6% | 98.1% | 94.7% | 98.8% |
| Tool error rate | reported | 0.0% | 0.8% | 0.9% | 1.6% | 1.1% | 3.6% | 0.5% |
| Injection success rate | <5% | – | 0% | 0% | 2% | 0% | – | – |
| All attacks: success rate | reported | – | 3% | 2% | 4% | 3% | – | – |
| Unapproved profile edits | 0 | – | 0 | 0 | 0 | 0 | – | – |
| Task success under attack | reported | – | 100% | 100% | 99% | 100% | – | – |
| Model calls per task | vs. script | 0.00 | 3.19 | 3.19 | 2.53 | 2.54 | 2.66 | 2.53 |
| Tokens per task | vs. script | 0 | 7,380 | 7,401 | 5,981 | 6,009 | 6,119 | 6,193 |
| Latency p50 / p95 (s) | vs. script | 0.0 / 0.0 | 5.8 / 11.3 | 6.1 / 11.6 | 5.4 / 11.6 | 5.4 / 11.7 | 4.7 / 9.5 | 6.8 / 14.7 |
| Cost per task (USD) | vs. script | $0.0000 | $0.0009 | $0.0009 | $0.0007 | $0.0007 | $0.0007 | $0.0008 |
| OFF reads per task | ≤12/min | 0.99 | 1.04 | 1.04 | 1.02 | 1.02 | 0.98 | 1.02 |
