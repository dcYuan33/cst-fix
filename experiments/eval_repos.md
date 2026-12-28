# 开源仓库实测指南

建议挑选 2–3 个结构清晰、知名度高的开源 Python 仓库，放到 `experiments/repos/`（已加入 `.gitignore`）后运行全量扫描，将统计结果整理到本文件并写入大作业报告。

## 推荐评测命令

```bash
mkdir -p experiments/repos reports
git clone --depth 1 https://github.com/pallets/click.git experiments/repos/click
git clone --depth 1 https://github.com/psf/requests.git experiments/repos/requests

python3 -m cstfix.cli scan experiments/repos/click/src \
  --db cstfix_results.db \
  --json reports/click.json \
  --md reports/click.md

python3 -m cstfix.cli fix experiments/repos/click/src --dry-run --md reports/click_diff.md
```

## 统计记录表（实测后填写）

| 仓库 | 版本/Commit | 扫描 `.py` 数 | 总命中数 | CSF001 | CSF002 | CSF003 | CSF004 | CSF005 | CSF006 |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `click` | - | - | - | - | - | - | - | - | - |
| `requests` | - | - | - | - | - | - | - | - | - |
