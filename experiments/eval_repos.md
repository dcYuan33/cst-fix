# 开源仓库实测指南与结果记录

本项目提供一键评测脚本 [run_eval.sh](run_eval.sh) 和统计绘图脚本 [plot_results.py](plot_results.py)，已对 `pallets/click` 与 `psf/requests` 两个知名开源 Python 仓库执行完整扫描、无损修复预览与规则命中统计。

## 1. 复现命令

在项目根目录终端中执行：

```bash
# 1) 克隆 click 与 requests 到 experiments/repos/ 并运行 scan 与 dry-run fix
bash experiments/run_eval.sh

# 2) 生成汇总 Markdown 表格与规则命中分布柱状图
uv run --with matplotlib python experiments/plot_results.py \
  reports/click.json reports/requests.json \
  --out-chart reports/rule_distribution.png \
  --out-table reports/summary_table.md
```

## 2. 实测统计汇总

| 仓库 | Commit | 扫描文件 | 问题文件 | 总命中数 | CSF001 | CSF002 | CSF003 | CSF004 | CSF005 | CSF006 |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `click` | `fb0a8e1` | 17 | 11 | 42 | 0 | 0 | 0 | 0 | 0 | 42 |
| `requests` | `411597a` | 19 | 7 | 21 | 0 | 0 | 0 | 0 | 1 | 20 |

统计柱状图见 [../docs/assets/rule_distribution.png](../docs/assets/rule_distribution.png)（本地生成副本位于 `reports/rule_distribution.png`）。

## 3. 典型修复 Diff（`requests`）

在 `experiments/repos/requests/src/requests/adapters.py` 中，`CSF005` 命中 1 处 docstring 后方的 `pass` 语句，`--dry-run` 生成的 diff 如下（完整保留原有文档字符串、空行与缩进）：

```diff
--- a/experiments/repos/requests/src/requests/adapters.py
+++ b/experiments/repos/requests/src/requests/adapters.py
@@ -608,7 +608,6 @@
         :param request: The :class:`PreparedRequest <PreparedRequest>` to add headers to.
         :param kwargs: The keyword arguments from the call to send().
         """
-        pass
 
     def proxy_headers(self, proxy: str) -> dict[str, str]:
         """Returns a dictionary of the headers to add to any request sent
```

## 4. 结果与误报/权衡分析

- **`CSF001`–`CSF004` 均为 0**：`click` 与 `requests` 都是高度成熟、长期接入自动化 CI linter 的开源项目，基础语法异味（`== None`、显式布尔比较、裸 `except:`、可变默认参数）在合并前就已被严格拦截。
- **`CSF005` 的风格权衡**：`requests/src/requests/adapters.py` 中命中的 `pass` 位于预留钩子方法的 docstring 之后。虽然移除 `pass` 后语法完全合法且不改变运行行为，但在阅读习惯上，部分开发者会刻意保留 `pass` 以强调“该方法默认无操作”，因此在自动修复前应结合 `--dry-run` 人工审查。
- **`CSF006` 占比最高**：`click` 命中 42 条、`requests` 命中 20 条，反映出复杂 CLI 解析与 HTTP 会话/适配器逻辑中较常见长函数或深层嵌套。这类结果适合作为重构候选清单，而不宜盲目拆分。
