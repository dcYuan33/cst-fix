# 开源仓库实测指南与结果模板

本项目提供一键评测脚本 [run_eval.sh](run_eval.sh) 和统计绘图脚本 [plot_results.py](plot_results.py)，可直接对 `pallets/click` 与 `psf/requests` 等真实开源 Python 仓库执行扫描、无损修复预览与规则命中统计。

## 1. 一键运行实测

在项目根目录终端中执行：

```bash
# 1) 克隆 click 与 requests 到 experiments/repos/ 并运行 scan 与 dry-run fix
bash experiments/run_eval.sh

# 2) 生成汇总 Markdown 表格与规则命中分布柱状图
uv run python experiments/plot_results.py \
  reports/click.json reports/requests.json \
  --out-chart reports/rule_distribution.png \
  --out-table reports/summary_table.md
```

> 若 `plot_results.py` 提示缺少 `matplotlib`，可临时执行 `uv run --with matplotlib python experiments/plot_results.py ...`，无需改动项目运行依赖。

## 2. 实测统计汇总（运行脚本后从 `reports/summary_table.md` 粘贴）

| 仓库 | 扫描文件 | 问题文件 | 总命中数 | CSF001 | CSF002 | CSF003 | CSF004 | CSF005 | CSF006 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `click` | 待实测填入 | 待实测填入 | 待实测填入 | - | - | - | - | - | - |
| `requests` | 待实测填入 | 待实测填入 | 待实测填入 | - | - | - | - | - | - |

## 3. 人工抽检与误报分析建议

- 从 `reports/click_diff.md` 和 `reports/requests_diff.md` 中挑选 **3–5 个最有代表性的 diff**（优先包含行内注释或空行保留效果）。
- 针对命中数最多的规则（通常是 `CSF006` 复杂度告警或 `CSF001`/`CSF002`），人工抽检 10–20 条记录，评估真实问题率与误报原因，例如：
  - `CSF001`：部分重写了 `__eq__` 的特殊对象（如 ORM 查询表达式）可能故意使用 `== None`。
  - `CSF003`：顶层兜底/日志清理场景可能有意捕获全部异常。
  - `CSF006`：状态机或命令行解析函数因历史原因行数较长，但结构清晰。
- 用 `git -C experiments/repos/click rev-parse --short HEAD` 记录实测时对应的 commit 号，确保结果可复现。
