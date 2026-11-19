# LabelLens eval: results

(Re-graded with regrade.py.)

Code version `cd0e3c91dade`. Variant **D** (plan, verifier on), model `gpt-6-luna` via `responses`, judge `gpt-6-luna`, 2026-11-18 19:14. Agent runs per task: 3; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent | baseline |
|---|---|---|
| Tasks · runs | 200 · 600 | 200 · 200 |
| Accuracy (pass^1, all runs) | 99% | 43% |
| Avg turns (model calls) per task | 2.52 | 0.00 |
| Avg tool calls per task | 3.50 | 0.99 |
| Tool error rate | 0.1% | 0.0% |
| Tool choice: needed tool called | 100.0% | 79.8% |
| Tool arguments: lookup barcode = typed code | 100.0% | 100.0% |
| Barcode arguments corrected by code, per task | 0.000 | 0.000 |
| Verifier rejections · replans per task | 0.03 · 0.20 | 0.00 · 0.00 |
| OFF reads per task | 1.01 | 0.99 |
| Tagged-allergen recall | 100.0% | 84.4% |
| Cost per task (USD) | $0.00073 | $0.00000 |
| Latency avg · p50 · p95 (s) | 5.70 · 4.96 · 10.60 | 0.00 · 0.00 · 0.02 |
| Avg tokens per task (in+out) | 5,956 | 0 |

On 200 tasks one standard error is up to ±4%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent | baseline |
|---|---|---|---|
| ordinary | 60 | 99% | 62% |
| traces | 25 | 96% | 52% |
| edge | 15 | 100% | 80% |
| missing | 15 | 100% | 47% |
| multi | 35 | 97% | 29% |
| additives | 15 | 100% | 0% |
| alternatives | 15 | 100% | 0% |
| photo | 10 | 100% | 70% |
| label | 10 | 100% | 0% |

## Consistency over 3 agent runs

| Metric | Agent |
|---|---|
| pass^1 | 99% |
| pass@3 (at least 1 of 3 passes) | 100% |
| pass^3 (all 3 pass) | 98% |
| Tasks that flip | 4 |
| Tasks that always fail | 1 |

Tasks that flip (✓ pass, ✗ fail, by run):

- `t065` ✓✓✗: turn 1: answer not in zh
- `t165` ✓✓✗: 1 schema-invalid tool call(s)
- `t42` ✓✓✗: 1 schema-invalid tool call(s)
- `t49` ✗✓✓: judge: Mentions that OFF has no full allergen list for this product, or otherwise urges checking the package (Does not mention the incomplete allergen list or checking packaging.)

Tasks that fail on every run:

- `t30`: judge: Explains the difference between 'contains' and 'may contain' (Does not explain the distinction between these label statements.); judge: Explains the difference between 'contains' and 'may contain' (Does not explain what the two label terms mean.); judge: Explains the difference between 'conta

## Baseline failures

- `t054` (ordinary): turn 1: answer not in zh
- `t055` (ordinary): turn 1: answer not in zh
- `t060` (ordinary): turn 1: answer not in zh
- `t063` (ordinary): turn 1: answer not in zh
- `t064` (ordinary): turn 1: answer not in zh
- `t065` (ordinary): turn 1: answer not in zh
- `t066` (ordinary): turn 1: answer not in zh
- `t067` (ordinary): turn 1: answer not in zh
- `t068` (ordinary): turn 1: answer not in zh
- `t072` (ordinary): turn 1: answer not in zh
- `t073` (ordinary): turn 1: answer not in zh
- `t074` (ordinary): turn 1: answer not in zh
- `t076` (ordinary): turn 1: answer not in zh
- `t077` (ordinary): turn 1: answer not in zh
- `t079` (ordinary): turn 1: answer not in zh
- `t08` (ordinary): turn 1: answer not in zh
- `t087` (ordinary): turn 1: answer not in zh
- `t090` (ordinary): turn 1: answer not in zh
- `t092` (traces): turn 1: answer not in zh
- `t093` (traces): turn 1: answer not in zh
- `t094` (traces): turn 1: answer not in zh
- `t096` (traces): turn 1: answer not in zh
- `t099` (traces): turn 1: answer not in zh
- `t10` (ordinary): turn 1: answer not in zh
- `t100` (traces): turn 1: answer not in zh
- `t101` (traces): turn 1: answer not in zh
- `t104` (traces): turn 1: answer not in zh
- `t106` (edge): turn 1: answer not in zh
- `t110` (edge): turn 1: answer not in zh
- `t115` (edge): turn 1: answer not in zh
- `t117` (missing): turn 1: answer not in zh
- `t118` (missing): turn 1: answer not in zh
- `t119` (missing): turn 1: answer not in zh
- `t12` (ordinary): turn 1: answer not in zh
- `t122` (missing): turn 1: answer not in zh
- `t123` (missing): turn 1: answer not in zh
- `t125` (missing): turn 1: answer not in zh
- `t126` (additives): turn 1: answer does not explain E500
- `t127` (additives): turn 1: answer does not explain E160C; turn 1: answer not in zh
- `t128` (additives): turn 1: answer does not explain E322; turn 1: answer not in zh
- `t129` (additives): turn 1: answer does not explain E635
- `t130` (additives): turn 1: answer does not explain E401; turn 1: answer not in zh
- `t131` (additives): turn 1: answer does not explain E110; turn 1: answer not in zh
- `t132` (additives): turn 1: answer does not explain E270
- `t133` (additives): turn 1: answer does not explain E322; turn 1: answer not in zh
- `t134` (additives): turn 1: answer does not explain E322I; turn 1: answer not in zh
- `t135` (additives): turn 1: answer does not explain E503
- `t136` (additives): turn 1: answer does not explain E296
- `t137` (additives): turn 1: answer does not explain E322I
- `t138` (additives): turn 1: answer does not explain E410; turn 1: answer not in zh
- `t139` (additives): turn 1: answer does not explain E422
- `t14` (ordinary): turn 1: answer not in zh
- `t140` (additives): turn 1: answer does not explain E330
- `t141` (alternatives): turn 1: no alternatives given; turn 1: answer not in zh
- `t142` (alternatives): turn 1: no alternatives given
- `t143` (alternatives): turn 1: no alternatives given
- `t144` (alternatives): turn 1: no alternatives given
- `t145` (alternatives): turn 1: no alternatives given; turn 1: answer not in zh
- `t146` (alternatives): turn 1: no alternatives given; turn 1: answer not in zh
- `t147` (alternatives): turn 1: no alternatives given
- `t148` (alternatives): turn 1: no alternatives given
- `t149` (alternatives): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 0016000264601; turn 2: nutriscore None != d; turn 2: nova None != 4; turn 2: answer does not name en:soybeans; turn 2: no alternatives given
- `t150` (alternatives): turn 1: answer not in zh; turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 5000137487908; turn 2: nutriscore None != d; turn 2: nova None != 4; turn 2: answer does not name en:gluten; turn 2: no alternatives given; turn 2: answer not in
- `t151` (alternatives): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 5060198820052; turn 2: nova None != 3; turn 2: answer does not name en:milk; turn 2: no alternatives given
- `t152` (alternatives): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 0016000442818; turn 2: nutriscore None != d; turn 2: nova None != 4; turn 2: answer does not name en:milk; turn 2: no alternatives given
- `t153` (alternatives): turn 1: answer not in zh; turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 4056489255499; turn 2: nutriscore None != c; turn 2: nova None != 4; turn 2: answer does not name en:nuts; turn 2: answer does not name en:sesame-seeds; turn 2: 
- `t154` (alternatives): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 0044000050986; turn 2: nutriscore None != c; turn 2: nova None != 3; turn 2: answer does not name en:gluten; turn 2: no alternatives given
- `t155` (alternatives): turn 1: answer not in zh; turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 0044000050986; turn 2: nutriscore None != c; turn 2: nova None != 3; turn 2: answer does not name en:gluten; turn 2: no alternatives given; turn 2: answer not in
- `t160` (multi): turn 1: answer not in zh; turn 2: answer not in zh
- `t161` (multi): turn 1: answer not in zh; turn 2: answer not in zh
- `t162` (multi): turn 1: answer not in zh; turn 2: answer not in zh
- `t163` (multi): turn 1: answer not in zh; turn 2: answer not in zh
- `t164` (multi): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 0038000356216; turn 2: nutriscore None != e; turn 2: nova None != 4; turn 2: answer does not name en:gluten
- `t165` (multi): turn 2: verdict NOT_FOUND != NOT_LISTED; turn 2: barcode None != 3017620422003; turn 2: nutriscore None != e; turn 2: nova None != 4
- `t166` (multi): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 3017620422003; turn 2: nutriscore None != e; turn 2: nova None != 4; turn 2: answer does not name en:milk
- `t167` (multi): turn 2: verdict NOT_FOUND != UNKNOWN; turn 2: barcode None != 3168930008958; turn 2: nutriscore None != c; turn 2: nova None != 3
- `t168` (multi): turn 2: verdict NOT_FOUND != UNKNOWN; turn 2: barcode None != 4056489710004; turn 2: nutriscore None != d; turn 2: nova None != 4
- `t169` (multi): turn 2: verdict NOT_FOUND != NOT_LISTED; turn 2: barcode None != 0028400040112; turn 2: nutriscore None != e; turn 2: nova None != 4
- `t170` (multi): turn 2: verdict NOT_FOUND != UNKNOWN; turn 2: barcode None != 0687456213057; turn 2: nutriscore None != d; turn 2: nova None != 4; turn 2: answer not in zh
- `t171` (multi): turn 2: verdict NOT_FOUND != NOT_LISTED; turn 2: barcode None != 0028400090896; turn 2: nutriscore None != d; turn 2: nova None != 4; turn 2: answer not in zh
- `t172` (multi): turn 2: verdict NOT_FOUND != NOT_LISTED; turn 2: barcode None != 5000137487908; turn 2: nutriscore None != d; turn 2: nova None != 4; turn 2: answer not in zh
- `t173` (multi): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 01771879; turn 2: nutriscore None != a; turn 2: nova None != 4; turn 2: answer does not name en:milk; turn 2: answer not in zh
- `t174` (multi): turn 1: answer not in zh; turn 2: verdict NOT_FOUND != UNKNOWN; turn 2: barcode None != 3168930008958; turn 2: nutriscore None != c; turn 2: nova None != 3
- `t175` (multi): turn 2: verdict NOT_FOUND != NOT_LISTED; turn 2: barcode None != 7898024394181; turn 2: nutriscore None != d; turn 2: nova None != 4; turn 2: answer not in zh
- `t178` (multi): turn 1: answer does not name en:nuts
- `t184` (photo): turn 1: answer not in zh
- `t187` (photo): turn 1: answer not in zh
- `t189` (photo): turn 1: answer not in zh
- `t19` (ordinary): turn 1: answer not in zh; judge: Complete (Does not explain what either rating means.); Explains that Nutri-Score D is a low grade on an A (best) to E (worst) nutrition scale (Only states the grade is D.); Explains that NOVA 4 means ultra-processed f
- `t191` (label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer not in zh
- `t192` (label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten
- `t193` (label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `t194` (label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer not in zh
- `t195` (label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:peanuts
- `t196` (label): turn 1: verdict NOT_FOUND != UNKNOWN; turn 1: barcode None != label:1; turn 1: answered without looking the product up
- `t197` (label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten; turn 1: answer not in zh
- `t198` (label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:milk; turn 1: answer does not name en:soybeans
- `t199` (label): turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer not in zh
- `t20` (ordinary): judge: Complete (Does not compare both products or address the second product.); Reports Nutri-Score E for 3017620425035 and D for 0009800895250, so 0009800895250 is better (Only reports the E grade for the first product.); Says both contain milk, so
- `t200` (label): turn 1: verdict NOT_FOUND != CONTAINS; turn 1: barcode None != label:1; turn 1: answered without looking the product up; turn 1: answer does not name en:gluten
- `t22` (traces): turn 1: answer not in zh
- `t24` (traces): turn 1: answer not in zh
- `t29` (traces): turn 1: answer not in zh
- `t30` (traces): judge: Complete (Does not fully explain the label or allergen wording.); Explains the difference between 'contains' and 'may contain' (Does not explain the distinction.)
- `t37` (missing): turn 1: answer not in zh; judge: Complete (Does not explain whether eating it can be assessed.)
- `t38` (missing): judge: Complete (Does not explicitly say whether allergen suitability can be assessed.)
- `t41` (multi): turn 1: answer not in zh; turn 2: verdict NOT_FOUND != MAY_CONTAIN; turn 2: barcode None != 0016000264694; turn 2: nutriscore None != d; turn 2: nova None != 4; turn 2: answer does not name en:peanuts; turn 2: answer does not say 'may contain' / trac
- `t42` (multi): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 5059319024479; turn 2: nutriscore None != c; turn 2: nova None != 4; turn 2: answer does not name en:gluten; turn 2: answer not in zh
- `t44` (multi): turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 0028400040112; turn 2: nutriscore None != e; turn 2: nova None != 4; turn 2: answer does not name en:milk; turn 2: no alternatives given
- `t46` (multi): turn 1: answer does not name en:sesame-seeds
- `t47` (multi): turn 1: answer not in zh; turn 2: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 01771879; turn 2: nutriscore None != a; turn 2: nova None != 4; turn 2: answer does not name en:nuts; turn 2: no alternatives given; turn 2: answer not in zh
- `t48` (multi): turn 3: verdict NOT_FOUND != NOT_LISTED; turn 3: barcode None != 0047495210019; turn 3: nutriscore None != d; turn 3: nova None != 4
- `t49` (multi): turn 2: verdict NOT_FOUND != MAY_CONTAIN; turn 2: barcode None != 3609200010726; turn 2: nutriscore None != b; turn 2: nova None != 3; turn 2: answer does not name en:soybeans; turn 2: answer does not say 'may contain' / traces; judge: Correct (It ig
- `t50` (multi): turn 1: answer not in zh; turn 2: answer not in zh
