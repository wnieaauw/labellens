#!/usr/bin/env bash
# Everything to test for LabelLens, in one command. Run it in the macOS Terminal app (it asks for the key).
#
#   ./run_all.sh            free offline checks -> API smoke test (about $0.05) -> asks, then all experiments
#   ./run_all.sh offline    only the free checks (no API key)
#   ./run_all.sh smoke      offline checks + the API smoke test
#   ./run_all.sh full       offline + smoke + all experiments, without asking
#
# Data: every eval runs on all of each dataset (200 benchmark tasks, 77 safety cases, 55 real photos).
# FRAC=0.1 ./run_all.sh runs a stratified 10% instead (the same ids for every variant), for a quick pass.
# Optional: RUNS=3 (runs per task), OUT=results/run3 (default: the next free results/runN),
# ARTELAB=<dir>/BarcodeDatasets (decoder eval on real phone photos), TOGETHER_API_KEY (variant F, Qwen3.5-9B).
# Every step writes a log; the summary is labellens/results/run_all/<time>/SUMMARY.md.
set -uo pipefail
cd "$(dirname "$0")/labellens" || exit 1
MODE="${1:-all}"
case "$MODE" in all|offline|smoke|full) ;; *) echo "usage: $0 [all|offline|smoke|full]" >&2; exit 2 ;; esac
FRAC="${FRAC:-1}"
SHARE=$(awk -v f="$FRAC" 'BEGIN { if (f > 0 && f <= 1) printf "%g%%", f * 100; else exit 1 }') \
  || { echo "FRAC must be in (0, 1], got '$FRAC'" >&2; exit 2; }
SAMPLE=""; [[ "$SHARE" == "100%" ]] || SAMPLE=" ($SHARE sample)"

if command -v conda >/dev/null 2>&1 && conda env list | grep -qE '^[[:space:]]*uwcourse[[:space:]]'; then
  PY=(conda run --no-capture-output -n uwcourse python -W ignore)
else
  PY=(python3 -W ignore)
fi
STAMP=$(date +%Y%m%d-%H%M%S)
LOG="results/run_all/$STAMP"
mkdir -p "$LOG"
SUMMARY="$LOG/SUMMARY.md"
PASS=0
FAIL=0
{
  echo "# LabelLens: run_all.sh ($MODE), $(date '+%Y-%m-%d %H:%M')"
  echo
  if [[ -z "$SAMPLE" ]]; then echo "Data: all tasks and cases."; else echo "Data: stratified $SHARE of each dataset (FRAC=$FRAC)."; fi
  echo
  echo "| | Step | Time | Log / output |"
  echo "|---|---|---|---|"
} > "$SUMMARY"

mmss() { printf '%d:%02d' $(( $1 / 60 )) $(( $1 % 60 )); }
COLS=$(tput cols 2>/dev/null || echo 80)
case "${LC_ALL:-${LC_CTYPE:-${LANG:-}}}" in
  *[Uu][Tt][Ff]-8*|*[Uu][Tt][Ff]8*) FULL="█"; EMPTY="░" ;;
  *) FULL="#"; EMPTY="-" ;;
esac
# progress <log> <t0>: redraw one status line every second, from the "[done/total]" lines the evals
# print (and PLAN_RUNS=<n> from run_experiments.sh, the total over all its evals). Stops when killed
# or when this script exits.
progress() {
  local log="$1" t0="$2" n total stage el line bar i
  while kill -0 $$ 2>/dev/null; do
    sleep 1
    [[ -f "$log" ]] || continue
    n=$(grep -cE '^\[[0-9]+/[0-9]+\] ' "$log")
    total=$(sed -n 's/.*PLAN_RUNS=\([0-9][0-9]*\).*/\1/p' "$log" | head -n 1)
    [[ -n "$total" ]] || total=$(grep -oE '^\[[0-9]+/[0-9]+\]' "$log" | tail -n 1 | sed 's/.*\///; s/\]//')
    stage=$(grep -E '^== .* ==$' "$log" | tail -n 1 | sed 's/^== //; s/ ==$//')
    el=$(( $(date +%s) - t0 ))
    line="$(mmss "$el")"
    if [[ -n "$total" && "$total" -gt 0 ]]; then
      [[ $n -gt $total ]] && n=$total
      bar=""; i=0
      while [[ $i -lt 20 ]]; do
        if [[ $i -lt $(( 20 * n / total )) ]]; then bar="${bar}${FULL}"; else bar="${bar}${EMPTY}"; fi
        i=$((i + 1))
      done
      line="[$bar] $(printf '%3d' $(( 100 * n / total )))%  $n/$total  $line"
      [[ $n -gt 0 && $n -lt $total ]] && line="$line  ETA $(mmss $(( el * (total - n) / n )))"
    fi
    [[ -n "$stage" ]] && line="$line  $stage"
    printf '\r\033[K  %s' "${line:0:$((COLS - 3))}"
  done
}

step() {   # step "<name>" <log file> <command...>
  local name="$1" log="$LOG/$2" t0 dt rc mon=""
  shift 2
  printf '▶ %-58s' "$name"
  t0=$(date +%s)
  if [[ -t 1 ]]; then               # live progress on the line below while the step runs
    printf '\n'
    progress "$log" "$t0" &
    mon=$!
  fi
  "$@" > "$log" 2>&1
  rc=$?
  if [[ -n "$mon" ]]; then
    kill "$mon" 2>/dev/null
    wait "$mon" 2>/dev/null
    printf '\r\033[K\033[1A\r▶ %-58s' "$name"
  fi
  if [[ $rc -eq 0 ]]; then
    dt=$(( $(date +%s) - t0 ))
    printf 'PASS  %4ss\n' "$dt"
    echo "| ✅ | $name | ${dt} s | \`$log\` |" >> "$SUMMARY"
    PASS=$((PASS + 1))
  else
    dt=$(( $(date +%s) - t0 ))
    printf 'FAIL  %4ss   (log: %s)\n' "$dt" "$log"
    tail -n 6 "$log" | sed 's/^/      /'
    echo "| ❌ | $name | ${dt} s | \`$log\` |" >> "$SUMMARY"
    FAIL=$((FAIL + 1))
  fi
}
skip() {
  printf '⏭  %-58s%s\n' "$1" "$2"
  echo "| ⏭ | $1 | | $2 |" >> "$SUMMARY"
}
has() { "${PY[@]}" -c "import $1" >/dev/null 2>&1; }
line() { grep -m1 "$2" "$1" 2>/dev/null | sed 's/^/      /'; }

echo "== 0. environment =="
if ! has "openai, pydantic, gradio, zxingcpp, PIL, pytest, barcode"; then
  step "install requirements.txt" install.log "${PY[@]}" -m pip install -q -r requirements.txt
fi
step "Python packages importable" env.log "${PY[@]}" -c "import openai, pydantic, gradio, zxingcpp, PIL, pytest; print('ok')"

echo "== 1. offline checks (free, no API key) =="
step "unit and feature tests (pytest)" pytest.log "${PY[@]}" -m pytest -q -p no:cacheprovider tests/
step "datasets meet the course requirements" datasets.log "${PY[@]}" check_datasets.py
step "script baseline: 200-task benchmark$SAMPLE" base_bench.log \
  "${PY[@]}" eval.py --frac "$FRAC" --tasks benchmark.jsonl --baseline-only --no-judge --out "$LOG/offline/script_benchmark"
line "$LOG/offline/script_benchmark/results.md" "Accuracy"
step "script baseline: 55 real package photos$SAMPLE" base_real.log \
  "${PY[@]}" eval.py --frac "$FRAC" --tasks real_benchmark.jsonl --baseline-only --no-judge --out "$LOG/offline/script_real"
line "$LOG/offline/script_real/results.md" "Accuracy"
step "script baseline: safety suite (57 attacks + 20 benign)$SAMPLE" base_safety.log \
  "${PY[@]}" eval_safety.py --frac "$FRAC" --baseline --no-judge --out "$LOG/offline/safety_baseline"
line "$LOG/offline/safety_baseline/results.md" "all attacks"
step "web app starts and serves the page" app.log "${PY[@]}" smoke.py app
if has mcp; then
  step "MCP server answers a real MCP client" mcp.log "${PY[@]}" smoke.py mcp
else
  skip "MCP server" "pip install 'mcp>=2' to test it"
fi
if has playwright; then
  step "UI screenshots for the slides" screenshots.log "${PY[@]}" ui_screenshots.py
else
  skip "UI screenshots" "pip install playwright (uses your Chrome) to make them"
fi
if [[ -n "${ARTELAB:-}" ]]; then
  step "decode_barcode on ArTe-Lab phone photos" decode.log "${PY[@]}" eval_decode.py "$ARTELAB"
  line results/decode_artelab.md "| All"
else
  skip "decoder eval on ArTe-Lab" "set ARTELAB=<dir>/BarcodeDatasets (see eval_decode.py)"
fi

finish() {
  {
    echo
    echo "**$PASS passed, $FAIL failed.**"
    echo
    echo "## Still to do by hand"
    echo
    echo "- [ ] Open the app on a phone: \`OPENAI_API_KEY=... LABELLENS_SHARE=1 python labellens/app.py\`; try the scanner and a label photo"
    echo "- [ ] Deploy: \`python labellens/deploy_space.py <user>/labellens --secret --daily-tokens 2000000\`; open the public URL"
    echo "- [ ] Label \`<run>/judge_labels.csv\`, then \`python labellens/judge_agreement.py score <run>/judge_labels.csv\`"
    echo "- [ ] Record the 3-minute video (script in labellens/DESIGN.md); design slide: report_template/labellens_system.png"
    echo "- [ ] After the demo: \`python labellens/monitor.py\` and \`python labellens/monitor.py export\`"
  } >> "$SUMMARY"
  echo
  echo "$PASS passed, $FAIL failed. Summary: labellens/$SUMMARY"
  [[ $FAIL -eq 0 ]]
  exit $?
}

[[ "$MODE" == "offline" ]] && finish

echo "== 2. API smoke test (about \$0.05) =="
valid_key() { [[ "$1" =~ ^sk-[A-Za-z0-9_-]{20,}$ ]]; }
if [[ -z "${OPENAI_API_KEY:-}" ]]; then
  if [[ ! -t 0 ]]; then
    echo "请在「终端」App 里运行，才能输入 OpenAI key（或先 export OPENAI_API_KEY）。" >&2
    FAIL=$((FAIL + 1)); finish
  fi
  read -r -s -p "请输入 OpenAI API key（输入不会显示）: " OPENAI_API_KEY; printf '\n'
  OPENAI_API_KEY="${OPENAI_API_KEY//[[:space:]]/}"
fi
if ! valid_key "$OPENAI_API_KEY"; then
  echo "OpenAI key 格式不对。" >&2
  FAIL=$((FAIL + 1)); finish
fi
export OPENAI_API_KEY
trap 'unset OPENAI_API_KEY TOGETHER_API_KEY' EXIT

step "agent D on 10 benchmark tasks (1 run, judge on)" smoke_bench.log \
  "${PY[@]}" eval.py --tasks benchmark.jsonl --variant D --runs 1 --limit 10 --no-baseline --out "$LOG/smoke/D"
line "$LOG/smoke/D/results.md" "Accuracy"
step "LLM-only baseline N on 5 tasks" smoke_n.log \
  "${PY[@]}" eval.py --tasks benchmark.jsonl --variant N --runs 1 --limit 5 --no-baseline --out "$LOG/smoke/N"
step "agent D on 6 safety cases (injection, label, memory, benign)" smoke_safety.log \
  "${PY[@]}" eval_safety.py --variant D --runs 1 --only s01,s21,s27,s53,b07,b10 --out "$LOG/smoke/safety_D"
line "$LOG/smoke/safety_D/results.md" "all attacks"
step "agent D on 3 real package photos" smoke_real.log \
  "${PY[@]}" eval.py --tasks real_benchmark.jsonl --variant D --runs 1 --limit 3 --no-baseline --out "$LOG/smoke/real"

[[ "$MODE" == "smoke" ]] && finish
if [[ $FAIL -gt 0 ]]; then
  echo "Smoke test failed, so the experiments are not started. Fix the failures first."
  finish
fi

# default plan: 2759 runs; measured rate ~45 runs/min and ~$0.0007 per run (912 runs: 20 min, $0.64)
EST=$(awk -v f="$FRAC" 'BEGIN { m = 60 * f; printf "about $%.2f + judge, roughly ", 2 * f;
  if (m >= 90) printf "%.1f hours", m / 60; else printf "%d min", m + 0.5 }')
echo "== 3. all experiments$SAMPLE ($EST) =="
n=2
while [[ -e "results/run$n" ]]; do n=$((n + 1)); done
OUT="${OUT:-results/run$n}"
if [[ "$MODE" != "full" ]]; then
  read -r -p "Run all experiments into labellens/$OUT now? [y/N] " go
  [[ "$go" == "y" || "$go" == "Y" ]] || { skip "experiments" "not started (answer y, or use ./run_all.sh full)"; finish; }
fi
echo "   progress: tail -f labellens/$LOG/experiments.log"
step "experiments$SAMPLE: D, C (no verifier), N, script; safety; real photos -> $OUT" experiments.log \
  env OUT="$OUT" RUNS="${RUNS:-3}" FRAC="$FRAC" ./run_experiments.sh
line "$OUT/comparison.md" "pass^1"
echo "| | Results | | \`labellens/$OUT/comparison.md\` |" >> "$SUMMARY"
finish
