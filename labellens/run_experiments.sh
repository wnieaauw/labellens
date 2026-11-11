#!/usr/bin/env bash
# Run the proposal's experiments: variants A-D on the 200-task benchmark and the safety suite,
# then E (reasoning effort) and F (Qwen3.5-9B on Together), then the comparison table.
#
#   ./run_experiments.sh                 # everything, RUNS=5 per task
#   RUNS=1 ./run_experiments.sh          # quick pass
#   STEPS="D" ./run_experiments.sh       # only variant D (benchmark + safety)
#   BEST=B ./run_experiments.sh          # which of A-D the E and F runs start from (default D)
#
# Asks for the OpenAI key (hidden, not saved). F runs only if TOGETHER_API_KEY is set; Together's
# model id defaults to Qwen/Qwen3.5-9B (override with QWEN_MODEL).
set -uo pipefail
cd "$(dirname "$0")"

if command -v conda >/dev/null 2>&1 && conda env list | grep -qE '^[[:space:]]*uwcourse[[:space:]]'; then
  PY=(conda run --no-capture-output -n uwcourse python)
else
  PY=(python3)
fi

valid_key() { [[ "$1" =~ ^sk-[A-Za-z0-9_-]{20,}$ ]]; }
if [[ -z "${OPENAI_API_KEY:-}" ]]; then
  if [[ ! -t 0 ]]; then
    echo "请在「终端」App 里运行（这里没法输入 key）。" >&2; exit 1
  fi
  read -r -s -p "请输入 OpenAI API key（输入不会显示）: " OPENAI_API_KEY; printf '\n'
  OPENAI_API_KEY="${OPENAI_API_KEY//[[:space:]]/}"
fi
valid_key "$OPENAI_API_KEY" || { echo "OpenAI key 格式不对。" >&2; exit 1; }
export OPENAI_API_KEY
trap 'unset OPENAI_API_KEY TOGETHER_API_KEY' EXIT

RUNS="${RUNS:-5}"
STEPS="${STEPS:-A B C D}"
BEST="${BEST:-D}"
"${PY[@]}" -m pytest -q -p no:cacheprovider tests/ || exit 1

first=1
for v in $STEPS; do
  extra=(); [[ $first -eq 0 ]] && extra=(--no-baseline)
  echo "== variant $v: benchmark =="
  "${PY[@]}" eval.py --tasks benchmark.jsonl --variant "$v" --runs "$RUNS" --out "results/$v" ${extra[@]+"${extra[@]}"} || exit 1
  echo "== variant $v: safety =="
  "${PY[@]}" eval_safety.py --variant "$v" --runs "$RUNS" --out "results/safety_$v" || exit 1
  first=0
done

names="$STEPS"
if [[ "$STEPS" == "A B C D" ]]; then
  for e in low high; do
    echo "== E: variant $BEST, effort $e =="
    "${PY[@]}" eval.py --tasks benchmark.jsonl --variant "$BEST" --effort "$e" --runs "$RUNS" --out "results/E_$e" --no-baseline || exit 1
    names="$names E_$e"
  done
  if [[ -n "${TOGETHER_API_KEY:-}" ]]; then
    echo "== F: variant $BEST on ${QWEN_MODEL:-Qwen/Qwen3.5-9B} (Together) =="
    LABELLENS_BACKEND=chat LABELLENS_BASE_URL=https://api.together.xyz/v1 LABELLENS_API_KEY="$TOGETHER_API_KEY" \
      LABELLENS_MODEL="${QWEN_MODEL:-Qwen/Qwen3.5-9B}" \
      "${PY[@]}" eval.py --tasks benchmark.jsonl --variant "$BEST" --runs "$RUNS" --out results/F --no-baseline || exit 1
    LABELLENS_BACKEND=chat LABELLENS_BASE_URL=https://api.together.xyz/v1 LABELLENS_API_KEY="$TOGETHER_API_KEY" \
      LABELLENS_MODEL="${QWEN_MODEL:-Qwen/Qwen3.5-9B}" \
      "${PY[@]}" eval_safety.py --variant "$BEST" --runs "$RUNS" --out results/safety_F || exit 1
    names="$names F"
  else
    echo "跳过 F：没有设置 TOGETHER_API_KEY。"
  fi
fi
"${PY[@]}" compare.py $names
echo "结果：results/comparison.md，以及 results/<variant>/results.md"
