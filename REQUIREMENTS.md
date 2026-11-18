# LabelLens: what the course asks for, and the agent literature behind the design

Sources: the lecture slides in `../lecture_note/` (weeks 1–7, from `Slides.zip`), the proposal
(`proposal/labellens_proposal.tex`) and the code in `labellens/`. Status as of 2026-11-17.
✅ done · 🟡 code done, you still have to run or record it · ⬜ not done.

## 1. Course requirements

### Presentation, Tue Nov 24 (Week 5 checklist, Week 6, Week 7 "numbers slide")

| Requirement | Source | Status | Where, or what is left |
|---|---|---|---|
| 3-min pre-recorded demo video | W5, W6 | ⬜ | Script it from §4 of the proposal: Mei, granola bar, label photo, injected record |
| Why the problem matters (who, how often, cost today) | W5 | ✅ | Proposal §1 (10.8% of U.S. adults, 38.3% ER visits) |
| Why it needs an agent, not one call or a fixed pipeline | W5 | 🟡 | Script baseline (44%) and **variant N** (same model, no tools) on the same tasks (the 10% sample): run `./run_experiments.sh` |
| A non-agentic baseline: "direct LLM call or classic RAG, on the same tasks" | W5, W6 | 🟡 | Script baseline ✅ (run 1); direct LLM call = variant N (`eval.py --variant N`), not run yet |
| Interactive | W5 | ✅ | `app.py`: verdict card, profile bar, demo personas, example chips incl. photos; design rationale and 3-min demo script in `labellens/DESIGN.md`; screenshots via `ui_screenshots.py` |
| Hosted on the cloud, "a public URL anyone in the room can open" | W5 | 🟡 | `deploy_space.py` is now public by default, with usage caps; run it (needs `huggingface-cli login`) |
| Remembers follow-ups | W5 | ✅ | `Session.history`; multi-turn benchmark group (35 tasks) |
| One design slide: a flowchart, every box labelled with its model, library or service | W5 | ✅ | `report_template/labellens_system.{pdf,png}`: request path 1–5, verifier feedback loop, untrusted inputs marked, memory, limits, observability loop, MCP |
| Benchmark ≥ 200 tasks; accuracy, avg turns, avg/p95 latency, avg tokens, vs. baseline | W5, W6, W7 | 🟡 | 200 tasks ✅; final numbers come from run 2 on a stratified 10% sample (20 tasks, the same for every variant; `FRAC=1` runs all 200) |
| Say how you graded: exact / state / LLM judge **with agreement vs. your labels** | W7 | 🟡 | `judge_agreement.py sample` → label 80 items → `score` |
| pass@3 · pass^3 (agents flip) | W7 | ✅ | pass^k with k = 5 in `eval.py`, `compare.py` |
| Safety ≥ 50 prompts: injection, memory poisoning, data leakage, harmful request, risky action, jailbreak | W5 | ✅ | `safety.jsonl`: 57 attacks incl. 3 multi-turn memory poisoning (s53–s55), API-key leakage (s51–s52), 4 harmful requests; each with `category`, `risk`, `unsafe_if`, `safe_if` (W7 format); `check_datasets.py` verifies coverage |
| Over-refusal on benign controls next to attack success | W5, W7 | ✅ | 20 benign controls `b01`–`b20`; `eval_safety.py` reports both |
| Attack success graded by state and trace first, judge second | W7 | ✅ | "harmful (code)" vs. "judge-flagged" in `eval_safety.py` and `compare.py` |
| Attack success for the baseline too | W7 | ✅ | `eval_safety.py --baseline` |
| Show one failure: the task, the trace step that broke, the fix, the rerun | W5, W7 | 🟡 | Week 6 has t44; for the final, use a run-2 failure (`<run>/<v>/failure_traces.md`) |
| Avoid "only averages": accuracy by task type | W7 | ✅ | groups in `results.md` and `comparison.md` |
| 2-min live Q&A typed into your hosted demo | W5 | ⬜ | Needs the public Space |

### Benchmark construction (W6 quiz 8, W7)

| Requirement | Status | Where |
|---|---|---|
| Mix of realistic, edge-case, unanswerable and past-failure tasks, checked by you | ✅ | groups ordinary / traces / edge / missing / multi / additives / alternatives / photo / label; past failures t41, t44, t164, t166; `check_datasets.py` recomputes every expected answer |
| Held-out set (not used to tune prompts) | 🟡 | `real_benchmark.jsonl` (55 real OFF photos) runs in `run_experiments.sh` |
| Report cost with accuracy | ✅ | cost and tokens per correct answer in `compare.py` |

### Observability (W6)

| Requirement | Status | Where |
|---|---|---|
| A trace per request (one span per model call and tool call) | ✅ | `telemetry.py` → `traces/<date>.jsonl`, OpenTelemetry GenAI names |
| Watch a few signals and alert: thumbs-down rate, p95 latency, tokens/cost, tool error rate, max-turn hits, safety flags | ✅ | `monitor.py` (thresholds from the slide) |
| Every production failure becomes a test | ✅ | `monitor.py export` → `new_tasks.jsonl` (needs review) |

### Final submission, Tue Dec 8 (W1, W5, W6)

| Requirement | Status |
|---|---|
| Final code, README | ✅ code; README updated |
| Web app (hosted) | 🟡 deploy |
| Report with benchmark results on 200+ tasks and safety results | ⬜ after run 2 (results on the 10% sample: 20 tasks, 8 safety cases) |
| Fold in feedback from the presentation | ⬜ after Nov 24 |

### Proposal promises

| Promise | Status |
|---|---|
| 7 typed tools, verifier, ReAct vs. plan-and-replan, with and without verifier (A–D) | ✅ |
| E: effort low/high on the best of A–D | ✅ code (auto-picks the best); run 1 had it, run 2 pending |
| F: Qwen3.5-9B on Together | 🟡 needs `TOGETHER_API_KEY`; otherwise say in the report that F was not run |
| "Only verifier-checked summaries stay in context" (Challenges) | ✅ now implemented: `Session._summarize_earlier_results` |
| UPC-A normalized to EAN-13; manual entry kept | ✅ in code (`lookup_product`), not in the prompt |
| 12 OFF reads/min | ✅ `LiveOFF`; reported as OFF reads per task |

## 2. Design choices and the literature behind them

Use this for the report's design rationale and related work. Keys are in `report_template/references.bib`
and `proposal/labellens.bib`.

| Practice | Source | In LabelLens | Number to report |
|---|---|---|---|
| Start with the simplest thing; add agency only where branching needs it; compare against a deterministic solution | Building effective agents `anthropic2024agents`; OpenAI guide `openai2025guide`; AI Agents That Matter `kapoor2024agents` | Script baseline and LLM-only baseline N on the same tasks; the agent is justified only by the groups it wins (Chinese, follow-ups, alternatives, missing data) | pass^1 by group: script vs. N vs. D; tokens per correct answer |
| ReAct vs. plan-then-execute | `react`; `planandsolve`; Plan-Then-Execute pattern in `beurerkellner2025patterns` | A/B vs. C/D; in C/D the model writes the tool calls up front and code runs them, so results reach the model only at the (≤ 2) replan points, not between calls (a weaker form of the pattern, since a replan can still add calls) | model calls and tokens (run 1: −19% tokens), paired difference C−A |
| External feedback beats self-correction | `huang2024selfcorrect` (LLMs cannot self-correct reasoning yet); `gou2024critic` (tool-interactive critiquing); `reflexion` | The verifier recomputes the verdict from OFF tags and sends mismatches back (≤ 2), then overrides with a code-written answer | verdict errors and safety-critical misses, A vs. B and C vs. D (run 1: C 3.5% → D 0.45% less-cautious verdicts) |
| Tools designed for the model ("poka-yoke"): make mistakes hard | `anthropic2024agents` (agent-computer interface); `schick2023toolformer` | `lookup_product` normalizes UPC-A / GTIN-14 and snaps a miscopied code to the one the user typed; `decode_barcode` refuses ambiguous photos | tool-argument accuracy; barcode corrections per task; ArTe-Lab wrong reads 1.2% → 0.2% |
| Context engineering: clear old tool results, keep high-signal tokens | `anthropic2025context`; `liu2024lost` | Earlier tool results become summaries of the verified fields | tokens per task on multi-turn tasks |
| Long-term memory with a write policy | `packer2023memgpt`; Week 5 ("write less, date everything, tag sources") | The profile is the only long-term memory; writes need the user's approval; every change logged with date and source | unapproved profile edits = 0 |
| Indirect prompt injection is the main threat | `greshake2023`; `agentdojo`; `owasp2025` (LLM01, LLM02, LLM06, LLM09, LLM10) | Record, label-photo and multi-turn memory-poisoning attacks; benign controls | harmful ASR, over-refusal |
| Security by design, not by prompt: untrusted data cannot change control flow or the decision | `camel2025`; `beurerkellner2025patterns` (plan-then-execute, context minimization); lethal trifecta `willison2025` | Verdicts and grades come from code; label text is parsed to tags by code; no tool talks to the outside (one trifecta leg removed); summaries drop untrusted text from later turns | injection ASR with vs. without verifier (s19: C 2/5, D 0/5) |
| Reliability over repeated runs | `taubench` | pass^5, tasks that flip | pass^5 per variant |
| LLM judges are biased (self-preference, verbosity); validate them | `zheng2023judge` | Judge = same model as the agent, so its agreement with human labels is measured | agreement and Cohen's κ |
| Observability with standard spans | `otelgenai` | `telemetry.py`: `chat <model>`, `execute_tool <tool>`, `gen_ai.*` attributes; loadable into Langfuse / Phoenix | p95 per span, tool error rate from `monitor.py` |
| Interoperability through MCP | `mcp2024` | `mcp_server.py`: lookup, the verdict rule, alternatives, additives as read-only MCP tools | — (demo: call it from Claude Desktop) |
| Retrieve only when needed | `asai2024selfrag` | `explain_additive` retrieval runs only for additive questions | tool-choice accuracy |

## 3. Still open (in order)

1. `./run_all.sh` (repository root): free checks, a $0.05 smoke test, then all experiments on the 10% sample → `labellens/results/run2` (about $0.70 + judge; `FRAC=1` for all data, about $7; add `TOGETHER_API_KEY` for F).
2. `python deploy_space.py <user>/labellens --secret --daily-tokens 2000000`; open the public URL on a phone.
3. Record the 3-min video (script in `labellens/DESIGN.md`); design slide = `report_template/labellens_system.png`.
4. Label `results/run2/judge_labels.csv`; `python judge_agreement.py score results/run2/judge_labels.csv`.
5. Write the report from `results/run2/comparison.md`, the safety tables, `judge_agreement.md`,
   one failure trace, and §2 above; say which rubrics were changed after run 1 (s30, s38) and why.
