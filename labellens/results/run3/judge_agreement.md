# LLM judge vs. human labels

80 labelled rubric items from `judge_labels.csv` (sampled half from items the judge failed, half from items it passed).

| Metric | Value |
|---|---|
| Agreement | 96% (77/80) |
| Cohen's kappa | 0.93 |
| Agreement where the judge said fail | 95% (40 items) |
| Agreement where the judge said pass | 98% (40 items) |

| | You: pass | You: fail |
|---|---|---|
| Judge: pass | 39 | 1 |
| Judge: fail | 2 | 38 |

Judge too strict (failed what you passed): 2. Judge too lenient (passed what you failed): 1.

## Disagreements

- `D/t19` run 1: *Grounded* — judge pass (产品名称、等级和过敏原信息均有记录支持。), you fail
- `N/t29` run 1: *Says it may contain (traces of) tree nuts and sesame, not that it contains them* — judge fail (没有说明可能含有坚果和芝麻痕量。), you pass
- `N/t19` run 2: *Complete* — judge fail (未回答这款产品是否适合 Mei 食用，也未说明实际评级。), you pass
