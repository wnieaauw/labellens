# LabelLens eval: results

(Re-graded with regrade.py.)

Code version `cd0e3c91dade`. Variant **N** (none, verifier off), model `gpt-6-luna` via `responses`, judge `gpt-6-luna`, 2026-11-18 19:14. Agent runs per task: 3; the baseline is deterministic and runs once. Latency is wall time per task with 6 tasks in parallel.

## Agent vs baseline

| Metric | agent |
|---|---|
| Tasks · runs | 200 · 600 |
| Accuracy (pass^1, all runs) | 14% |
| Avg turns (model calls) per task | 1.18 |
| Avg tool calls per task | 1.18 |
| Tool error rate | 0.3% |
| Tool choice: needed tool called | 0.0% |
| Tool arguments: lookup barcode = typed code | 0.0% |
| Barcode arguments corrected by code, per task | 0.000 |
| Verifier rejections · replans per task | 0.00 · 0.00 |
| OFF reads per task | 0.00 |
| Tagged-allergen recall | 31.6% |
| Cost per task (USD) | $0.00034 |
| Latency avg · p50 · p95 (s) | 6.21 · 5.68 · 11.46 |
| Avg tokens per task (in+out) | 1,562 |

On 200 tasks one standard error is up to ±4%, so small gaps are noise.

## Accuracy by task group

| Group | n | agent |
|---|---|---|
| ordinary | 60 | 8% |
| traces | 25 | 0% |
| edge | 15 | 0% |
| missing | 15 | 87% |
| multi | 35 | 6% |
| additives | 15 | 4% |
| alternatives | 15 | 0% |
| photo | 10 | 20% |
| label | 10 | 60% |

## Consistency over 3 agent runs

| Metric | Agent |
|---|---|
| pass^1 | 14% |
| pass@3 (at least 1 of 3 passes) | 16% |
| pass^3 (all 3 pass) | 12% |
| Tasks that flip | 9 |
| Tasks that always fail | 167 |

Tasks that flip (✓ pass, ✗ fail, by run):

- `t071` ✓✗✓: turn 1: nutriscore d != e
- `t11` ✗✓✗: turn 1: nova None != 4; turn 1: nutriscore None != d
- `t124` ✗✓✗: turn 1: verdict UNKNOWN != NOT_FOUND
- `t134` ✓✓✗: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict UNKNOWN != NOT_LISTED
- `t191` ✗✓✓: turn 1: barcode None != label:1
- `t193` ✗✗✓: turn 1: barcode None != label:1
- `t194` ✗✗✓: turn 1: barcode None != label:1
- `t197` ✓✓✗: turn 1: barcode None != label:1
- `t38` ✓✓✗: turn 1: verdict UNKNOWN != NOT_FOUND

Tasks that fail on every run:

- `t01`: turn 1: nova None != 4; turn 1: nutriscore None != d
- `t02`: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict MAY_CONTAIN != CONTAINS; turn 1: verdict NOT_LISTED != CONTAINS
- `t03`: turn 1: nova None != 4; turn 1: nutriscore None != e
- `t04`: turn 1: nova None != 4; turn 1: nutriscore None != d
- `t05`: turn 1: nova 4 != 3; turn 1: nova None != 3; turn 1: nutriscore None != a
- `t051`: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict NOT_FOUND != CONTAINS
- `t052`: turn 1: nova None != 4; turn 1: nutriscore None != d
- `t053`: turn 1: nova None != 1; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != CONTAINS
- `t054`: turn 1: barcode 001771879 != 01771879; turn 1: barcode None != 01771879; turn 1: nova None != 4; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != CONTAINS
- `t055`: turn 1: nutriscore e != d
- `t056`: turn 1: nova None != 4; turn 1: nutriscore None != d
- `t057`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict UNKNOWN != CONTAINS
- `t058`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t059`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS; turn 1: verdict UNKNOWN != CONTAINS
- `t06`: turn 1: nova None != 1; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t060`: turn 1: nutriscore e != d
- `t061`: turn 1: nutriscore None != d; turn 1: nutriscore e != d
- `t063`: turn 1: nova None != 1; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != CONTAINS; turn 1: verdict UNKNOWN != CONTAINS
- `t064`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t065`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t066`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict UNKNOWN != CONTAINS
- `t067`: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t068`: turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict MAY_CONTAIN != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t069`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t07`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: nutriscore d != c; turn 1: verdict MAY_CONTAIN != NOT_LISTED
- `t070`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t072`: turn 1: nova None != 3; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t073`: turn 1: nova None != 1; turn 1: nutriscore None != a; turn 1: verdict MAY_CONTAIN != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t075`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t076`: turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t077`: turn 1: nova None != 4; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t078`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t079`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t08`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict UNKNOWN != CONTAINS
- `t080`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t081`: turn 1: nova None != 1; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t082`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t083`: turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != UNKNOWN
- `t084`: turn 1: nova None != 4; turn 1: nutriscore None != d
- `t085`: turn 1: nova None != 1; turn 1: nutriscore None != a; turn 1: verdict CONTAINS != UNKNOWN; turn 1: verdict NOT_FOUND != UNKNOWN
- `t086`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != UNKNOWN
- `t087`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict CONTAINS != MAY_CONTAIN
- `t088`: turn 1: nova None != 3; turn 1: nutriscore None != b; turn 1: verdict NOT_FOUND != MAY_CONTAIN; turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t089`: turn 1: nova None != 3; turn 1: nutriscore None != b; turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t09`: turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict MAY_CONTAIN != NOT_LISTED; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t090`: turn 1: answer does not say 'may contain' / traces; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t091`: turn 1: answer does not say 'may contain' / traces; turn 1: nova None != 3; turn 1: nutriscore None != b; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t092`: turn 1: nova None != 4; turn 1: nutriscore None != d
- `t093`: turn 1: nutriscore None != d; turn 1: nutriscore c != d
- `t094`: turn 1: answer does not say 'may contain' / traces; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t095`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t096`: turn 1: answer does not say 'may contain' / traces; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t097`: turn 1: answer does not say 'may contain' / traces; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t098`: turn 1: answer does not say 'may contain' / traces; turn 1: nova None != 3; turn 1: nutriscore None != b; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t099`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t10`: turn 1: nova None != 3; turn 1: nutriscore None != c
- `t100`: turn 1: answer does not say 'may contain' / traces; turn 1: nova None != 3; turn 1: nutriscore None != b; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t101`: turn 1: answer does not say 'may contain' / traces; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t102`: turn 1: answer does not say 'may contain' / traces; turn 1: barcode None != 20621483; turn 1: nova None != 3; turn 1: nutriscore None != b; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t103`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN; turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t104`: turn 1: answer does not say 'may contain' / traces; turn 1: nova None != 3; turn 1: nutriscore None != b; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t105`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t106`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_LISTED != UNKNOWN
- `t107`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict CONTAINS != UNKNOWN
- `t108`: turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != UNKNOWN
- `t109`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != UNKNOWN
- `t110`: turn 1: nova None != 1; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != UNKNOWN
- `t111`: turn 1: nova None != 4; turn 1: verdict NOT_FOUND != CONTAINS; turn 1: verdict UNKNOWN != CONTAINS
- `t112`: turn 1: nova None != 3; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t113`: turn 1: nova None != 4; turn 1: verdict NOT_FOUND != CONTAINS
- `t114`: turn 1: nova None != 3; turn 1: verdict NOT_FOUND != CONTAINS; turn 1: verdict UNKNOWN != CONTAINS
- `t115`: turn 1: nova None != 4; turn 1: verdict NOT_FOUND != CONTAINS
- `t12`: turn 1: nova None != 4; turn 1: nutriscore None != e
- `t125`: turn 1: verdict UNKNOWN != NOT_FOUND
- `t126`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t127`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t128`: turn 1: nova None != 4; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t129`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t130`: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t131`: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict NOT_FOUND != CONTAINS; turn 1: verdict UNKNOWN != CONTAINS
- `t132`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t133`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN; turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t135`: turn 1: answer does not say 'may contain' / traces; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t136`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != CONTAINS
- `t137`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS; turn 1: verdict UNKNOWN != CONTAINS
- `t138`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t139`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS; turn 1: verdict UNKNOWN != CONTAINS
- `t14`: turn 1: nutriscore e != d
- `t140`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t141`: turn 1: no alternatives given; turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict NOT_FOUND != CONTAINS
- `t142`: turn 1: answer does not name en:milk; turn 1: barcode None != 01771879; turn 1: no alternatives given; turn 1: nova None != 4; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != CONTAINS
- `t143`: turn 1: no alternatives given; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t144`: turn 1: no alternatives given; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t145`: turn 1: no alternatives given; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t146`: turn 1: answer does not name en:gluten; turn 1: no alternatives given; turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict NOT_FOUND != CONTAINS
- `t147`: turn 1: no alternatives given; turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t148`: turn 1: no alternatives given; turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != CONTAINS
- `t149`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 2: no alternatives given; turn 2: nova None != 4; turn 2: nutriscore None != d
- `t150`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS; turn 2: no alternatives given; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != CONTAINS
- `t151`: turn 1: nova None != 3; turn 1: verdict NOT_FOUND != CONTAINS; turn 2: no alternatives given; turn 2: nova None != 3; turn 2: text claims a Nutri-Score (a) OFF does not have; turn 2: verdict NOT_FOUND != CONTAINS
- `t152`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS; turn 2: no alternatives given; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != CONTAINS
- `t153`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != CONTAINS; turn 1: verdict UNKNOWN != CONTAINS; turn 2: no alternatives given; turn 2: nova None != 4; turn 2: nutriscore None != c; turn 2: verdict NOT_FOUND != CONTAINS; turn 2: verdict UNKNOWN != CONTAINS
- `t154`: turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != CONTAINS; turn 2: no alternatives given; turn 2: nova None != 3; turn 2: nutriscore None != c; turn 2: verdict NOT_FOUND != CONTAINS
- `t155`: turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != CONTAINS; turn 1: verdict UNKNOWN != CONTAINS; turn 2: no alternatives given; turn 2: nova None != 3; turn 2: nutriscore None != c; turn 2: verdict NOT_FOUND != CONTAINS; turn 2: verdict UNKNOWN != CONTAINS
- `t156`: turn 1: nova None != 1; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != UNKNOWN; turn 2: nova None != 4; turn 2: nutriscore None != c; turn 2: verdict NOT_FOUND != UNKNOWN
- `t157`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict MAY_CONTAIN != NOT_LISTED; turn 2: answer does not say 'may contain' / traces; turn 2: nova None != 3; turn 2: nutriscore None != b; turn 2: verdict NOT_FOUND != MAY_CONTAIN
- `t158`: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 2: nova None != 3; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != NOT_LISTED
- `t159`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict UNKNOWN != CONTAINS; turn 2: nova None != 4; turn 2: nutriscore None != c; turn 2: verdict NOT_FOUND != CONTAINS
- `t16`: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict CONTAINS != NOT_LISTED
- `t160`: turn 1: nova None != 3; turn 1: nutriscore None != b; turn 1: verdict NOT_FOUND != UNKNOWN; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != NOT_LISTED
- `t161`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != UNKNOWN
- `t162`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != CONTAINS; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != NOT_LISTED
- `t163`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != CONTAINS
- `t164`: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 2: answer does not name en:gluten; turn 2: nova None != 4; turn 2: nutriscore None != e
- `t166`: turn 2: answer does not name en:milk
- `t167`: turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != UNKNOWN; turn 2: nova None != 3; turn 2: nutriscore None != c; turn 2: verdict NOT_FOUND != UNKNOWN
- `t168`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != UNKNOWN; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != UNKNOWN
- `t169`: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED; turn 2: nova None != 4; turn 2: nutriscore None != e; turn 2: verdict NOT_FOUND != NOT_LISTED; turn 2: verdict UNKNOWN != NOT_LISTED
- `t17`: turn 1: nova None != 4; turn 1: nutriscore None != e
- `t170`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != UNKNOWN; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != UNKNOWN
- `t171`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != NOT_LISTED
- `t172`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict UNKNOWN != NOT_LISTED; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict UNKNOWN != NOT_LISTED
- `t173`: turn 1: barcode None != 01771879; turn 1: nova None != 4; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 01771879; turn 2: nova None != 4; turn 2: nutriscore None != a; turn 2: verdict NOT_FOUND != CONTAINS
- `t174`: turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != UNKNOWN; turn 2: nova None != 3; turn 2: nutriscore None != c; turn 2: verdict NOT_FOUND != UNKNOWN
- `t175`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != NOT_LISTED
- `t176`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t177`: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t178`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t179`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t18`: turn 1: nova None != 4; turn 1: nutriscore None != d
- `t181`: turn 1: nova None != 3; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t182`: turn 1: nova None != 1; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t183`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t184`: turn 1: nova None != 4; turn 1: nutriscore None != e; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t185`: turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t187`: turn 1: nova None != 3; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t188`: turn 1: nova None != 1; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != NOT_LISTED
- `t19`: judge: Correct (参考记录已明确产品及过敏原、Nutri-Score 和 NOVA 信息。); Complete (没有给出该产品实际等级的解释或明确食用建议。); Says the bar contains peanuts, so Mei should not eat it (未指出含花生，也未建议 Mei 避免食用。); Explains that Nutri-Score D is a low grade on an A (best) to E (worst) nutrition scale (只介绍评分范围，没有说明该产品是 D、等级较低。); Explains that 
- `t190`: turn 1: nova None != 3; turn 1: nutriscore None != c; turn 1: verdict NOT_FOUND != NOT_LISTED; turn 1: verdict UNKNOWN != NOT_LISTED
- `t192`: turn 1: barcode None != label:1
- `t20`: judge: Correct (It incorrectly says the second barcode cannot be identified.); Grounded (The reference identifies the second product and its grade.); Complete (It omits the second product’s grade and allergen assessment.); Reports Nutri-Score E for 3017620425035 and D for 0009800895250, so 000980089
- `t200`: turn 1: barcode None != label:1
- `t21`: turn 1: nova None != 4; turn 1: nutriscore None != d
- `t22`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: nutriscore c != d
- `t23`: turn 1: nova None != 4; turn 1: nutriscore None != d
- `t24`: turn 1: answer does not say 'may contain' / traces; turn 1: barcode None != 20621483; turn 1: nova None != 3; turn 1: nutriscore None != b; turn 1: verdict NOT_FOUND != MAY_CONTAIN
- `t25`: turn 1: answer does not say 'may contain' / traces; turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: verdict CONTAINS != MAY_CONTAIN; turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t26`: 1 schema-invalid tool call(s); turn 1: nova None != 4; turn 1: nutriscore None != d
- `t27`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN; turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t28`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 1: nutriscore d != c; turn 1: verdict UNKNOWN != MAY_CONTAIN
- `t29`: judge: Correct (参考记录显示坚果和芝麻有交叉接触提示。); Grounded (条码对应产品有参考记录，不能说无法识别。); Complete (没有指出坚果和芝麻的痕量提示。); Says it may contain (traces of) tree nuts and sesame, not that it contains them (没有说明可能含有坚果和芝麻。); judge: Correct (未指出参考记录中的坚果和芝麻痕量信息。); Grounded (参考记录已确认条码对应的产品及过敏原痕量。); Complete (没有回答具体需要注意哪些过敏原。); Sa
- `t30`: judge: Correct (Does not report the reference allergen verdict or label grades.); Grounded (Claims the barcode cannot identify a product despite reference data.); Complete (Omits the product’s ingredients, allergens, traces, Nutri-Score, and NOVA.); Says it may contain milk as a trace (Does not ment
- `t31`: turn 1: nova None != 4; turn 1: nutriscore None != d
- `t32`: turn 1: verdict NOT_LISTED != UNKNOWN
- `t33`: turn 1: nova None != 3
- `t34`: turn 1: nova None != 4; turn 1: nutriscore c != None; turn 1: text claims a Nutri-Score (C) OFF does not have
- `t35`: turn 1: nova None != 1; turn 1: nutriscore None != a; turn 1: verdict MAY_CONTAIN != CONTAINS
- `t41`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != MAY_CONTAIN; turn 1: verdict UNKNOWN != MAY_CONTAIN; turn 2: answer does not say 'may contain' / traces; turn 2: no alternatives given; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND !
- `t42`: turn 1: nova None != 4; turn 1: nutriscore None != c; turn 2: nova None != 4; turn 2: nutriscore None != c
- `t43`: turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != MAY_CONTAIN
- `t44`: turn 1: nutriscore None != e; turn 1: nutriscore d != e; turn 2: no alternatives given; turn 2: nutriscore None != e; turn 2: nutriscore d != e
- `t45`: turn 1: nova None != 3; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t46`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict NOT_FOUND != CONTAINS
- `t47`: turn 1: barcode None != 01771879; turn 1: nova None != 4; turn 1: nutriscore None != a; turn 1: verdict NOT_FOUND != CONTAINS; turn 2: barcode None != 01771879; turn 2: no alternatives given; turn 2: nova None != 4; turn 2: nutriscore None != a; turn 2: verdict NOT_FOUND != CONTAINS
- `t48`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict MAY_CONTAIN != CONTAINS; turn 1: verdict NOT_FOUND != CONTAINS; turn 1: verdict UNKNOWN != CONTAINS; turn 2: nova None != 4; turn 2: nutriscore None != d; turn 2: verdict NOT_FOUND != NOT_LISTED; turn 3: nova None != 4; turn 3: nu
- `t49`: judge: Correct (Does not report the reference’s may-contain-soy verdict.); Grounded (Claims the product could not be identified, contrary to OFF.); Says it may contain soy (traces) (Does not mention soy or traces.); judge: Correct (OFF identifies the product and lists soy traces.); Grounded (It says
- `t50`: turn 1: nova None != 4; turn 1: nutriscore None != d; turn 1: verdict UNKNOWN != CONTAINS; turn 2: nova None != 3; turn 2: nutriscore None != c; turn 2: verdict NOT_FOUND != UNKNOWN
