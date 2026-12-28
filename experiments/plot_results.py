"""读取 cst-fix 导出的 JSON 报告，生成汇总 Markdown 表格与规则命中分布柱状图。

用法示例：
    python3 experiments/plot_results.py reports/click.json reports/requests.json \
        --out-chart reports/rule_distribution.png \
        --out-table reports/summary_table.md
"""

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

ALL_RULES = ["CSF001", "CSF002", "CSF003", "CSF004", "CSF005", "CSF006", "CSF007"]


def load_report(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    data["_label"] = path.stem
    return data


def build_markdown_table(reports: List[Dict[str, Any]]) -> str:
    headers = ["报告", "扫描文件", "问题文件", "总命中数", *ALL_RULES]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| :--- | " + " | ".join("---:" for _ in headers[1:]) + " |",
    ]
    for rep in reports:
        counts = rep.get("rule_counts", {})
        row = [
            f"`{rep['_label']}`",
            str(rep.get("files_scanned", 0)),
            str(rep.get("files_with_issues", 0)),
            str(rep.get("total_findings", 0)),
            *(str(counts.get(rid, 0)) for rid in ALL_RULES),
        ]
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines) + "\n"


def plot_rule_distribution(reports: List[Dict[str, Any]], output_path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    n_repos = len(reports)
    n_rules = len(ALL_RULES)
    x_positions = list(range(n_rules))
    bar_width = min(0.75 / max(n_repos, 1), 0.35)
    colors = ["#2563EB", "#0D9488", "#D97706", "#7C3AED", "#DC2626"]

    fig, ax = plt.subplots(figsize=(9, 4.8), dpi=160)
    for idx, rep in enumerate(reports):
        counts = [int(rep.get("rule_counts", {}).get(rid, 0)) for rid in ALL_RULES]
        offset = (idx - (n_repos - 1) / 2) * bar_width
        xs = [x + offset for x in x_positions]
        bars = ax.bar(
            xs,
            counts,
            width=bar_width,
            label=rep["_label"],
            color=colors[idx % len(colors)],
            edgecolor="white",
            linewidth=0.6,
        )
        for bar, val in zip(bars, counts):
            if val > 0:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    val + max(counts) * 0.02 + 0.1,
                    str(val),
                    ha="center",
                    va="bottom",
                    fontsize=8,
                )

    ax.set_xticks(x_positions)
    ax.set_xticklabels(ALL_RULES)
    ax.set_ylabel("Findings Count")
    ax.set_title("cst-fix Rule Hit Distribution Across Open-Source Repositories")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if n_repos > 1:
        ax.legend(frameon=False)

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path)
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description="汇总 cst-fix JSON 报告并绘制规则分布柱状图")
    parser.add_argument("reports", nargs="+", help="一个或多个 JSON 报告路径")
    parser.add_argument("--out-chart", default="reports/rule_distribution.png", help="输出柱状图路径")
    parser.add_argument("--out-table", default="reports/summary_table.md", help="输出汇总 Markdown 表格路径")
    args = parser.parse_args()

    loaded = [load_report(Path(p)) for p in args.reports]
    table_md = build_markdown_table(loaded)

    out_table = Path(args.out_table)
    out_table.parent.mkdir(parents=True, exist_ok=True)
    out_table.write_text(table_md, encoding="utf-8")
    print(f"已生成汇总表格: {out_table}\n")
    print(table_md)

    out_chart = Path(args.out_chart)
    plot_rule_distribution(loaded, out_chart)
    print(f"已生成统计图表: {out_chart}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
