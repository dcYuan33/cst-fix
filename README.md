# cst-fix

基于 **LibCST**（Concrete Syntax Tree）的开源 Python 代码异味检测与**无损自动修复**工具。

与 Python 内置 `ast` 相比，`libcst` 在解析和改写源码时会完整保留原有的**注释、空行、缩进与代码排版**，适合对真实开源项目进行静态扫描并输出可审查的 `unified diff`。

## 功能特性

- **无损静态分析与自动修复**：覆盖 6 条典型 Python 代码异味规则（`CSF001`–`CSF006`）。
- **精确行列号定位**：基于 `libcst.metadata.PositionProvider`。
- **安全预览与语法校验**：默认 `--dry-run` 输出标准 `diff`，每次改写后自动通过 `ast.parse` 校验语法合法性。
- **结果持久化与报告导出**：支持写入 SQLite 数据库（`--db`），并导出 JSON / Markdown 统计报告。

## 内置规则

| 规则 ID | 名称 | 模式 | 说明 |
| :--- | :--- | :--- | :--- |
| `CSF001` | `none-comparison` | 检测 + 自动修复 | 将 `== None` / `!= None` 改写为 `is None` / `is not None` |
| `CSF002` | `bool-comparison` | 检测 + 自动修复 | 将 `== True` / `!= False` 等改写为 `is` / `is not` |
| `CSF003` | `bare-except` | 检测 + 自动修复 | 将裸 `except:` 改写为 `except Exception:` |
| `CSF004` | `mutable-default-arg` | 检测 + 自动修复 | 将可变默认参数改为 `None` 并在函数体首部（docstring 后）初始化 |
| `CSF005` | `redundant-pass` | 检测 + 自动修复 | 移除非空代码块中冗余的 `pass` 语句 |
| `CSF006` | `function-complexity` | 仅检测 | 提示超过 50 行或控制流嵌套深度超过 4 的函数 |

## 快速开始

本项目使用 `uv` 管理依赖（配置见 `pyproject.toml`）：

```bash
# 同步运行依赖（libcst）与开发依赖（pytest）
uv sync

# 查看内置规则
uv run cst-fix rules

# 扫描样例文件并导出 JSON / Markdown / SQLite
uv run cst-fix scan tests/fixtures/sample_smells.py \
  --db cstfix_results.db \
  --json reports/sample.json \
  --md reports/sample.md

# 预览无损自动修复 diff（不修改原文件）
uv run cst-fix fix tests/fixtures/sample_smells.py --dry-run

# 查看历史扫描记录
uv run cst-fix history --db cstfix_results.db
```

## 运行测试

```bash
uv run pytest -v
```

## 开源仓库实测与出图

```bash
# 拉取 click 与 requests 并执行扫描与 dry-run diff 预览
bash experiments/run_eval.sh

# 汇总 JSON 报告并生成规则分布柱状图
uv run --with matplotlib python experiments/plot_results.py \
  reports/click.json reports/requests.json \
  --out-chart reports/rule_distribution.png \
  --out-table reports/summary_table.md
```

详见 [experiments/eval_repos.md](experiments/eval_repos.md) 与 [docs/report.md](docs/report.md)。
