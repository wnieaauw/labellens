#!/usr/bin/env bash
# 在 Finder 里双击运行：会打开终端，提示输入 OpenAI key，然后跑完整评测。
cd "$(dirname "$0")"
./run_hw6.sh "$@"
status=$?
echo
if [[ $status -eq 0 ]]; then echo "完成。结果在 results/ 文件夹里。"; else echo "运行出错（退出码 $status），请把上面的报错发给 Claude。"; fi
read -r -p "按回车关闭窗口……" _
