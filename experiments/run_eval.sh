#!/usr/bin/env bash
set -euo pipefail

# 一键拉取开源 Python 仓库并运行 cst-fix 扫描、dry-run diff 与统计汇总
mkdir -p experiments/repos reports

clone_if_missing() {
  local name="$1"
  local url="$2"
  if [ ! -d "experiments/repos/${name}" ]; then
    git clone --depth 1 "${url}" "experiments/repos/${name}"
  fi
}

clone_if_missing click https://github.com/pallets/click.git
clone_if_missing requests https://github.com/psf/requests.git

UV_CMD="uv"
if ! command -v uv >/dev/null 2>&1 && command -v mise >/dev/null 2>&1; then
  UV_CMD="mise exec -- uv"
fi

${UV_CMD} run cst-fix scan experiments/repos/click/src \
  --db cstfix_results.db \
  --json reports/click.json \
  --md reports/click.md

${UV_CMD} run cst-fix fix experiments/repos/click/src \
  --dry-run \
  --md reports/click_diff.md

${UV_CMD} run cst-fix scan experiments/repos/requests/src \
  --db cstfix_results.db \
  --json reports/requests.json \
  --md reports/requests.md

${UV_CMD} run cst-fix fix experiments/repos/requests/src \
  --dry-run \
  --md reports/requests_diff.md

echo "扫描完成！JSON/Markdown 报告已输出到 reports/，接下来运行 plot_results.py 即可生成图表。"
