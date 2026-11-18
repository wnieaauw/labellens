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

## Quick start

```bash
./run_all.sh                  # everything to test now: offline checks, API smoke test, then (asks) all experiments (10% sample)
./run_all.sh offline          # only the free checks (no key), about 1 minute
cd labellens
pip install -r requirements.txt
pytest -q tests/              # 56 offline tests, no API key
OPENAI_API_KEY=sk-... python app.py   # web app
./run_experiments.sh          # all experiments on a 10% sample (FRAC=1: all data); asks for the key
```

## Working together

- Never commit API keys. `.env` is ignored.
- Branch per feature (`git switch -c planner`), open a pull request, merge to `main`.
- Rerun `pytest` and, after prompt or tool changes, the full eval before merging.

## Milestones

- Nov 17: Week 6 eval harness (done)
- Built: plan-and-replan controller, all 7 proposal tools, Qwen backend, safety suite (57 attacks +
  20 benign controls), 200-task benchmark, 55 real-photo tasks, web app, deploy script, judge-agreement
  tool. Run 1 (A–E, `labellens/results/run1`) predates the latest agent changes: rerun with
  `./run_experiments.sh` (→ `results/run2`) before quoting numbers. Run 2 uses
  a stratified 10% sample: 20 of 200 tasks, 8 of 77 safety cases, 6 of 55 real photos,
  the same ids for every variant; those are the final numbers.
- Nov 24: presentation. Benchmark ≥200 tasks, agent vs baseline, safety ≥50 prompts, demo video
- Dec 8: final code, hosted web app, report
