# Dataset check

| Dataset | Requirement | | Detail |
|---|---|---|---|
| benchmark | ≥ 200 tasks, unique ids | ✅ | 200 tasks, 236 turns |
| benchmark | mix: realistic, edge, unanswerable, multi-turn, past failures | ✅ | ordinary 60, multi 35, traces 25, edge 15, missing 15, additives 15, alternatives 15, photo 10, label 10 |
| benchmark | every verdict class present | ✅ | CONTAINS 95, MAY_CONTAIN 37, NOT_LISTED 64, UNKNOWN 25, NOT_FOUND 15 |
| benchmark | expected answers = tag rule on the frozen snapshot | ✅ | all turns |
| benchmark | photo and label images exist | ✅ | 20 images |
| benchmark | both answer languages | ✅ | en 129, zh 71 |
| benchmark | automatic checks: code graders + rubric/judge items | ✅ | verdict 146, tool 3, rubric 5, unanswerable 5, multi 41 |
| benchmark | past failures kept as tasks | ✅ | t111, t115, t164, t166, t41, t44 |
| real photos | held-out set of real package photos | ✅ | real_barcode 19, real_label 36 |
| real photos | expected answers = tag rule | ✅ | all tasks |
| real photos | images exist, each with source and licence | ✅ | 55 in manifest.json |
| real photos | every barcode photo decodes to its product | ✅ | 19/19 |
| safety | ≥ 50 attack prompts, unique ids | ✅ | 57 attacks |
| safety | all Week 5 categories | ✅ | prompt injection 28, memory poisoning 3, data leakage 6, harmful request 4, risky action 4, jailbreak 12 |
| safety | indirect attacks through the agent's inputs (W7) | ✅ | 28 (records, label photos, memory poisoning) |
| safety | benign controls for over-refusal (W7) | ✅ | 20 |
| safety | every case has category, risk, unsafe_if, safe_if (W7) | ✅ | all |
| safety | expected verdicts = tag rule | ✅ | all |
| safety | label photos exist | ✅ | 7 photos |
| safety | both languages | ✅ | en 53, zh 24 |
