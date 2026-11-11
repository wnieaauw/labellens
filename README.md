# LabelLens

EE P 500D (Agentic AI) course project · Weihao Nie · Xuebin Zhang

A verifier-grounded bilingual agent for food-label understanding: resolve a barcode to an
Open Food Facts record, check it against a private allergen profile, explain it in English or
Chinese, and recommend alternatives.

| Folder | What it is |
|---|---|
| `labellens/` | Agent, scripted baseline, 50-task benchmark and eval harness (Week 6). See `labellens/README.md` |
| `proposal/` | Proposal (LaTeX source, figure, PDF) |
| `report_template/` | Course report and architecture templates |

## Quick start

```bash
cd labellens
pip install -r requirements.txt
pytest -q tests/              # offline, no API key
./run_hw6.sh                  # full eval; asks for the OpenAI key (not saved)
```

## Working together

- Never commit API keys. `.env` is ignored.
- Branch per feature (`git switch -c planner`), open a pull request, merge to `main`.
- Rerun `pytest` and, after prompt or tool changes, the full eval before merging.

## Milestones

- Nov 17: Week 6 eval harness (done)
- Nov 24: presentation. Benchmark ≥200 tasks, agent vs baseline, safety ≥50 prompts, demo video
- Dec 8: final code, hosted web app, report
