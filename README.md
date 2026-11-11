# LabelLens

EE P 500D (Agentic AI) course project · Weihao Nie · Xuebin Zhang

A verifier-grounded bilingual agent for food-label understanding: resolve a barcode to an
Open Food Facts record, check it against a private allergen profile, explain it in English or
Chinese, and recommend alternatives.

| Folder | What it is |
|---|---|
| `labellens/` | Agent, baseline, web app, 200-task benchmark, safety suite, eval harness. See `labellens/README.md`; Week 6 write-up in `labellens/WEEK6.md` |
| `proposal/` | Proposal (LaTeX source, figure, PDF) |
| `report_template/` | Course report and architecture templates |

## Quick start

```bash
cd labellens
pip install -r requirements.txt
pytest -q tests/              # offline, no API key
OPENAI_API_KEY=sk-... python app.py   # web app
./run_experiments.sh          # all experiments; asks for the OpenAI key (not saved)
```

## Working together

- Never commit API keys. `.env` is ignored.
- Branch per feature (`git switch -c planner`), open a pull request, merge to `main`.
- Rerun `pytest` and, after prompt or tool changes, the full eval before merging.

## Milestones

- Nov 17: Week 6 eval harness (done)
- Built: plan-and-replan controller, all 7 proposal tools, Qwen backend, safety suite (50),
  200-task benchmark, web app, deploy script. Experiment runs not yet done.
- Nov 24: presentation. Benchmark ≥200 tasks, agent vs baseline, safety ≥50 prompts, demo video
- Dec 8: final code, hosted web app, report
