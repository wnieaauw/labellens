#!/usr/bin/env bash
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

if command -v conda >/dev/null 2>&1 && conda env list | grep -qE '^[[:space:]]*uwcourse[[:space:]]'; then
  PYTHON_CMD=(conda run --no-capture-output -n uwcourse python)
else
  PYTHON_CMD=(python3)
fi

if ! "${PYTHON_CMD[@]}" -c 'import openai, pydantic, pytest' >/dev/null 2>&1; then
  echo "正在安装运行所需的 Python 包……"
  "${PYTHON_CMD[@]}" -m pip install -q -r requirements.txt
fi

echo "== 离线测试（不需要 key）=="
"${PYTHON_CMD[@]}" -m pytest -q -p no:cacheprovider tests/ || exit 1

# OpenAI key 形如 sk-...：只含字母、数字、-、_，没有空格或中文
valid_key() { [[ "$1" =~ ^sk-[A-Za-z0-9_-]{20,}$ ]]; }

if [[ -n "${OPENAI_API_KEY:-}" ]] && ! valid_key "$OPENAI_API_KEY"; then
  echo "环境变量里的 OPENAI_API_KEY 格式不对，请重新输入。" >&2
  unset OPENAI_API_KEY
fi
if [[ -z "${OPENAI_API_KEY:-}" && ! -t 0 ]]; then
  echo "这里没法输入 key（不是交互式终端，例如在 Claude Code 里用 ! 运行）。" >&2
  echo "请在 macOS 的「终端」App 里运行 ./run_hw6.sh，或在 Finder 里双击 run_hw6.command。" >&2
  exit 1
fi
for attempt in 1 2 3; do
  [[ -n "${OPENAI_API_KEY:-}" ]] && break
  read -r -s -p "请输入 OpenAI API key（输入不会显示）: " key
  printf '\n'
  key="${key//[[:space:]]/}"
  if valid_key "$key"; then
    OPENAI_API_KEY="$key"
  else
    echo "这不像一个 OpenAI key（应以 sk- 开头，只含字母数字）。请确认剪贴板里是 key 再粘贴。" >&2
  fi
  unset key
done
if [[ -z "${OPENAI_API_KEY:-}" ]]; then
  echo "没有有效的 API key，已取消运行。" >&2
  exit 1
fi
export OPENAI_API_KEY
trap 'unset OPENAI_API_KEY' EXIT

# 默认用 proposal 里的 GPT-6 Luna；换模型：LABELLENS_MODEL=gpt-4o-mini ./run_hw6.sh
export LABELLENS_MODEL="${LABELLENS_MODEL:-gpt-6-luna}"
echo "模型: ${LABELLENS_MODEL}；agent 每个任务跑 3 遍，baseline 跑 1 遍"
echo "== 评测 =="
"${PYTHON_CMD[@]}" eval.py "$@"
echo "结果在 $SCRIPT_DIR/results/: results.md, failure_traces.md, runs.jsonl"
