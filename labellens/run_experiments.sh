#!/usr/bin/env bash
# Run the experiments for the report on ONE frozen code version, into a fresh folder:
#   tests -> script baseline on the safety suite -> each variant in STEPS on the benchmark (with the
#   script baseline) and the safety suite -> each item in EXTRA -> comparison table -> judge-label sample.
#
# Default (what the course asks for, plus one ablation), 3 runs per task for pass@3 / pass^3:
#   D      our agent (plan-and-replan + verifier)       benchmark + safety
#   C      D without the verifier (ablation)            benchmark + safety
#   N      LLM-only baseline: same model, no tools      benchmark
#   real   D + script on the 55 held-out real photos
#   script non-agentic baseline, on the benchmark and the safety suite
#   = 2759 runs, about $2 plus the judge, roughly 1 hour.
#
#   ./run_experiments.sh                       # the default above, into results/run2
#   OUT=results/run3 ./run_experiments.sh      # another folder (it must not exist yet)
#   FRAC=0.1 ./run_experiments.sh              # a stratified 10% of each dataset, for a quick pass
#   STEPS="A B C D" EXTRA="E F N real" RUNS=5 BEST=auto ./run_experiments.sh
#                                              # the proposal's full set: A-D, effort low/high (E) and
#                                              # Qwen3.5-9B (F, needs TOGETHER_API_KEY) on the best of A-D
#
# Asks for the OpenAI key (hidden, not saved). F needs TOGETHER_API_KEY (QWEN_MODEL overrides the id).
set -uo pipefail
cd "$(dirname "$0")"

if command -v conda >/dev/null 2>&1 && conda env list | grep -qE '^[[:space:]]*uwcourse[[:space:]]'; then
  PY=(conda run --no-capture-output -n uwcourse python)
else
  PY=(python3)
fi

RUNS="${RUNS:-3}"
OUT="${OUT:-results/run2}"
STEPS="${STEPS:-D C}"            # agent variants: benchmark + safety
EXTRA="${EXTRA:-N real}"         # after them: E, F, N, real (in this order of the list)
BEST="${BEST:-D}"                # the variant E, F and real use; auto = best of STEPS by pass^1
FRAC="${FRAC:-1}"
for x in $EXTRA; do
  case "$x" in E|F|N|real) ;; *) echo "EXTRA: unknown item '$x' (use E F N real)" >&2; exit 2 ;; esac
done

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
for x in $EXTRA; do
  case "$x" in
    E) PLAN=$(( PLAN + 2 * RUNS * NB )) ;;
    F) [[ -n "${TOGETHER_API_KEY:-}" ]] && PLAN=$(( PLAN + RUNS * (NB + NS) )) ;;
    N) PLAN=$(( PLAN + RUNS * NB )) ;;
    real) PLAN=$(( PLAN + NR + RUNS * NR )) ;;
  esac
done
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
if [[ "$BEST" == "auto" ]]; then
  BEST=$("${PY[@]}" compare.py --dir "$OUT" --best $STEPS | tail -1)
fi
echo "$BEST" > "$OUT/best.txt"
for x in $EXTRA; do
  case "$x" in
    E)
      for e in low high; do
        echo "== E: variant $BEST, effort $e =="
        "${PY[@]}" eval.py --frac "$FRAC" --tasks benchmark.jsonl --variant "$BEST" --effort "$e" --runs "$RUNS" --out "$OUT/E_$e" --no-baseline || exit 1
        names="$names E_$e"
      done ;;
    F)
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
        echo "跳过 F：没有设置 TOGETHER_API_KEY。"
      fi ;;
    N)
      echo "== N: LLM-only baseline (same model, no tools) =="
      "${PY[@]}" eval.py --frac "$FRAC" --tasks benchmark.jsonl --variant N --runs "$RUNS" --out "$OUT/N" --no-baseline || exit 1
      names="$names N" ;;
    real)
      echo "== real-photo benchmark: variant $BEST + script =="
      "${PY[@]}" eval.py --frac "$FRAC" --tasks real_benchmark.jsonl --variant "$BEST" --runs "$RUNS" --out "$OUT/real" || exit 1 ;;
  esac
done
"${PY[@]}" compare.py --dir "$OUT" $names
"${PY[@]}" judge_agreement.py sample --dir "$OUT"
echo "结果：$OUT/comparison.md，$OUT/<variant>/results.md，真实照片：$OUT/real/results.md"
echo "下一步：在 $OUT/judge_labels.csv 的 your_label 列填 yes/no，然后运行"
echo "  python judge_agreement.py score $OUT/judge_labels.csv"
