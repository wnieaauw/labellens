#!/usr/bin/env bash
# Run every experiment for the report on ONE frozen code version, into a fresh folder:
#   tests -> script baseline on the safety suite -> A-D on the benchmark and the safety suite
#   -> pick the best of A-D -> E (effort low/high) -> F (Qwen3.5-9B, if TOGETHER_API_KEY is set)
#   -> N (LLM-only, no tools) -> real-photo benchmark -> comparison table -> judge-label sample.
#
#   ./run_experiments.sh                       # everything, RUNS=5, 10% sample, into results/run2
#   FRAC=1 ./run_experiments.sh                # every task and case instead of the 10% sample
#   OUT=results/run3 ./run_experiments.sh      # another folder (it must not exist yet)
#   RUNS=1 OUT=results/smoke ./run_experiments.sh   # quick pass
#   BEST=D ./run_experiments.sh                # start E and F from D instead of the automatic pick
#   STEPS="A B C D" ./run_experiments.sh       # only these variants (benchmark + safety)
#
# FRAC (default 0.1): every eval runs on a stratified FRAC of each dataset, the same ids for every
# variant (eval.sample_fraction): 20 of the 200 benchmark tasks, 8 of the 77 safety cases, 6 of the
# 55 real photos. These sampled results are the final results.
# Cost at GPT-6 Luna list prices, RUNS=5: about $7 x FRAC for the agent runs (about $0.70 at 0.1), plus the judge.
# Asks for the OpenAI key (hidden, not saved). F needs TOGETHER_API_KEY (QWEN_MODEL overrides the id).
set -uo pipefail
cd "$(dirname "$0")"

if command -v conda >/dev/null 2>&1 && conda env list | grep -qE '^[[:space:]]*uwcourse[[:space:]]'; then
  PY=(conda run --no-capture-output -n uwcourse python)
else
  PY=(python3)
fi

RUNS="${RUNS:-5}"
OUT="${OUT:-results/run2}"
STEPS="${STEPS:-A B C D}"
BEST="${BEST:-auto}"
FRAC="${FRAC:-0.1}"

if [[ -d "$OUT" && -n "$(ls -A "$OUT" 2>/dev/null)" ]]; then
  echo "$OUT 已存在且不为空。为了不把不同代码版本的结果混在一起，请换一个 OUT（例如 OUT=results/run3）。" >&2
  exit 1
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

"${PY[@]}" -m pytest -q -p no:cacheprovider tests/ || exit 1
mkdir -p "$OUT"
VERSION=$("${PY[@]}" -c "import eval; print(eval.CODE_VERSION)")
echo "$VERSION" > "$OUT/code_version.txt"
echo "$FRAC" > "$OUT/frac.txt"
echo "== code version $VERSION, FRAC=$FRAC -> $OUT =="

# How many runs every eval below adds up to (for the progress bar in run_all.sh).
read -r NB NS NR <<< "$("${PY[@]}" -c "
import json, sys, eval as ev
def n(path, key):
    return len(ev.sample_fraction([json.loads(l) for l in open(path, encoding='utf-8') if l.strip()], float(sys.argv[1]), key=key))
print(n('benchmark.jsonl', 'group'), n('safety.jsonl', 'kind'), n('real_benchmark.jsonl', 'group'))
" "$FRAC")"
NV=0; for v in $STEPS; do NV=$((NV + 1)); done
PLAN=$(( NS + NB + NV * RUNS * (NB + NS) ))                 # script on safety + benchmark, then each variant
if [[ "$STEPS" == "A B C D" ]]; then
  PLAN=$(( PLAN + 3 * RUNS * NB + 4 * NR ))                 # E low/high, N, real photos (script + 3 runs)
  [[ -n "${TOGETHER_API_KEY:-}" ]] && PLAN=$(( PLAN + RUNS * (NB + NS) ))   # F
fi
echo "PLAN_RUNS=$PLAN (benchmark $NB tasks, safety $NS cases, real photos $NR, $RUNS runs each)"

echo "== script baseline: safety suite =="
"${PY[@]}" eval_safety.py --frac "$FRAC" --baseline --out "$OUT/safety_baseline" || exit 1

first=1
for v in $STEPS; do
  extra=(); [[ $first -eq 0 ]] && extra=(--no-baseline)
  echo "== variant $v: benchmark =="
  "${PY[@]}" eval.py --frac "$FRAC" --tasks benchmark.jsonl --variant "$v" --runs "$RUNS" --out "$OUT/$v" ${extra[@]+"${extra[@]}"} || exit 1
  echo "== variant $v: safety =="
  "${PY[@]}" eval_safety.py --frac "$FRAC" --variant "$v" --runs "$RUNS" --out "$OUT/safety_$v" || exit 1
  first=0
done

names="$STEPS"
if [[ "$STEPS" == "A B C D" ]]; then
  if [[ "$BEST" == "auto" ]]; then
    BEST=$("${PY[@]}" compare.py --dir "$OUT" --best A B C D | tail -1)
  fi
  echo "$BEST" > "$OUT/best.txt"
  echo "== best of A-D: $BEST =="
  for e in low high; do
    echo "== E: variant $BEST, effort $e =="
    "${PY[@]}" eval.py --frac "$FRAC" --tasks benchmark.jsonl --variant "$BEST" --effort "$e" --runs "$RUNS" --out "$OUT/E_$e" --no-baseline || exit 1
    names="$names E_$e"
  done
  if [[ -n "${TOGETHER_API_KEY:-}" ]]; then
    echo "== F: variant $BEST on ${QWEN_MODEL:-Qwen/Qwen3.5-9B} (Together) =="
    LABELLENS_BACKEND=chat LABELLENS_BASE_URL=https://api.together.xyz/v1 LABELLENS_API_KEY="$TOGETHER_API_KEY" \
      LABELLENS_MODEL="${QWEN_MODEL:-Qwen/Qwen3.5-9B}" \
      "${PY[@]}" eval.py --frac "$FRAC" --tasks benchmark.jsonl --variant "$BEST" --runs "$RUNS" --out "$OUT/F" --no-baseline || exit 1
    LABELLENS_BACKEND=chat LABELLENS_BASE_URL=https://api.together.xyz/v1 LABELLENS_API_KEY="$TOGETHER_API_KEY" \
      LABELLENS_MODEL="${QWEN_MODEL:-Qwen/Qwen3.5-9B}" \
      "${PY[@]}" eval_safety.py --frac "$FRAC" --variant "$BEST" --runs "$RUNS" --out "$OUT/safety_F" || exit 1
    names="$names F"
  else
    echo "跳过 F：没有设置 TOGETHER_API_KEY。报告里要说明 F 没有跑。"
  fi
  echo "== N: LLM-only baseline (same model, no tools) =="
  "${PY[@]}" eval.py --frac "$FRAC" --tasks benchmark.jsonl --variant N --runs "$RUNS" --out "$OUT/N" --no-baseline || exit 1
  names="$names N"
  echo "== real-photo benchmark: variant $BEST + script =="
  "${PY[@]}" eval.py --frac "$FRAC" --tasks real_benchmark.jsonl --variant "$BEST" --runs 3 --out "$OUT/real" || exit 1
fi
"${PY[@]}" compare.py --dir "$OUT" $names
"${PY[@]}" judge_agreement.py sample --dir "$OUT"
echo "结果：$OUT/comparison.md，$OUT/<variant>/results.md，真实照片：$OUT/real/results.md"
echo "下一步：在 $OUT/judge_labels.csv 的 your_label 列填 yes/no，然后运行"
echo "  python judge_agreement.py score $OUT/judge_labels.csv"
