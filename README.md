# LabelLens

EE P 500D (Agentic AI) course project · Weihao Nie · Xuebin Zhang

A verifier-grounded bilingual agent for food-label understanding: resolve a barcode to an
Open Food Facts record, check it against a private allergen profile, explain it in English or
Chinese, and recommend alternatives.

| Folder | What it is |
|---|---|
| `labellens/` | Agent, baselines (script, LLM-only), web app, 200-task benchmark, safety suite, eval harness. See `labellens/README.md`; Week 6 write-up in `labellens/WEEK6.md` |
| `run_all.sh` | One command for every test; summary in `labellens/results/run_all/<time>/SUMMARY.md` |
| `REQUIREMENTS.md` | Course requirements from the slides vs. status; the agent literature behind each design choice; what is still open |
| `proposal/` | Proposal (LaTeX source, figure, PDF) |
| `report_template/` | Course report and architecture templates; final system figure `labellens_system.{tex,pdf,png}` |

## Live web app

**<https://labellens-b2pw.onrender.com>** (Render free plan: if nobody has used it for 15 minutes, the
first request takes about a minute while it wakes up). Type a barcode such as `3017620425035` or attach a
label photo, then ask follow-up questions in the same chat ("Why?", "Any alternative without milk?",
"用中文解释"). The sidebar holds the allergen profile; demo personas switch it in one tap. The hosted demo
stops answering on 2027-01-01 (`LABELLENS_EXPIRES` in `render.yaml`).

## Setup

```bash
cd labellens
pip install -r requirements.txt       # Python 3.10+
export OPENAI_API_KEY=sk-...          # the agent, the LLM-only baseline and the judge; not needed for the tests or the scripted baseline
pytest -q tests/                      # 59 offline tests, no API key
```

## Run the agent

```bash
python app.py                         # web app at http://127.0.0.1:7860: chat, photos, follow-up questions
LABELLENS_OFF=snapshot python app.py  # same, on the frozen 40-product snapshot instead of the live OFF API
```

## Run the baselines

```bash
python eval.py --tasks benchmark.jsonl --baseline-only --no-judge   # scripted baseline: no model, no key (44% on code checks)
python eval.py --tasks benchmark.jsonl --variant N --no-baseline    # LLM-only baseline: same model, no tools
```

## Run the benchmark

```bash
python eval.py --tasks benchmark.jsonl --variant D          # 200 tasks x 3 runs: agent (D) and the scripted baseline
python eval.py --tasks real_benchmark.jsonl --variant D     # 55 tasks on real package photos
python eval_safety.py --variant D --runs 3                  # safety suite: 57 attacks + 20 benign controls
python compare.py --dir results                             # variants against the proposal's targets
python regrade.py --dir results/run3 D C N                  # regrade saved runs without model calls
./run_experiments.sh                                        # every experiment in the report (~1 h, < $2); asks for the key
```

Results land in `labellens/results/<name>/` (`results.md`, `runs.jsonl` with full traces,
`failure_traces.md`). The report's numbers are from `labellens/results/run3/`. Variants A–F are listed in
`labellens/README.md`. `./run_all.sh` runs every check and experiment in one command
(`./run_all.sh offline`: only the free checks, about 1 minute).

## Working together

- Never commit API keys. `.env` is ignored.
- Branch per feature (`git switch -c planner`), open a pull request, merge to `main`.
- Rerun `pytest` and, after prompt or tool changes, the full eval before merging.

## Milestones

- Nov 17: Week 6 eval harness (done)
- Built: plan-and-replan controller, all 7 proposal tools, Qwen backend, safety suite (57 attacks +
  20 benign controls), 200-task benchmark, 55 real-photo tasks, web app, deploy script, judge-agreement
  tool. Run 1 (A–E, `labellens/results/run1`) predates the latest agent changes: rerun with
  `./run_all.sh` (→ `results/run3`, all tasks and cases) before quoting numbers.
- Nov 24: presentation. Benchmark ≥200 tasks, agent vs baseline, safety ≥50 prompts, demo video
- Dec 8: final code, hosted web app, report
