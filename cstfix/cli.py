"""cst-fix 命令行接口（scan / fix / rules / history）。"""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from cstfix import __version__
from cstfix.config import load_config
from cstfix.engine import scan_path
from cstfix.models import ScanSummary
from cstfix.rules import RULE_REGISTRY
from cstfix.sarif import export_sarif
from cstfix.storage import ResultStorage


def _print_summary_text(summary: ScanSummary, show_diff: bool = False) -> None:
    for file_res in summary.file_results:
        if file_res.error:
            print(f"[ERROR] {file_res.file_path}: {file_res.error}")
            continue

        for finding in file_res.findings:
            status = "FIXED" if finding.fixed else finding.severity.upper()
            print(
                f"{finding.file_path}:{finding.line}:{finding.column}: "
                f"{finding.rule_id} [{status}] {finding.message}"
            )

        if show_diff and file_res.diff:
            print(file_res.diff, end="" if file_res.diff.endswith("\n") else "\n")

    print("\n--- 扫描汇总 ---")
    print(f"目标路径: {summary.target_path}")
    print(f"已扫描文件: {summary.files_scanned}")
    print(f"存在问题文件: {summary.files_with_issues}")
    print(f"解析/读取错误: {summary.files_with_errors}")
    print(f"发现问题总数: {summary.total_findings}")
    if summary.total_fixed:
        print(f"可修复/已修复数: {summary.total_fixed}")
    if summary.files_modified:
        print(f"已写回修改文件: {summary.files_modified}")
    if summary.rule_counts:
        print("规则分布:")
        for rule_id, count in sorted(summary.rule_counts.items()):
            print(f"  {rule_id}: {count}")


def _export_json(summary: ScanSummary, output_path: Path) -> None:
    payload = {
        "target_path": summary.target_path,
        "files_scanned": summary.files_scanned,
        "files_with_issues": summary.files_with_issues,
        "files_modified": summary.files_modified,
        "files_with_errors": summary.files_with_errors,
        "total_findings": summary.total_findings,
        "total_fixed": summary.total_fixed,
        "rule_counts": summary.rule_counts,
        "findings": [
            {
                "rule_id": f.rule_id,
                "file_path": f.file_path,
                "line": f.line,
                "column": f.column,
                "severity": f.severity,
                "message": f.message,
                "fixable": f.fixable,
                "fixed": f.fixed,
            }
            for res in summary.file_results
            for f in res.findings
        ],
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _export_markdown(summary: ScanSummary, output_path: Path) -> None:
    lines = [
        "# cst-fix 扫描报告",
        "",
        f"- **目标路径**: `{summary.target_path}`",
        f"- **已扫描文件**: {summary.files_scanned}",
        f"- **存在问题文件**: {summary.files_with_issues}",
        f"- **发现问题总数**: {summary.total_findings}",
        f"- **已修复/可修复**: {summary.total_fixed}",
        "",
        "## 规则命中统计",
        "",
        "| 规则 ID | 名称 | 命中数 |",
        "| :--- | :--- | ---: |",
    ]
    for rule_id, count in sorted(summary.rule_counts.items()):
        name = RULE_REGISTRY[rule_id].name if rule_id in RULE_REGISTRY else "-"
        lines.append(f"| `{rule_id}` | {name} | {count} |")

    lines.extend(["", "## 典型 Diff 预览", ""])
    diff_count = 0
    for res in summary.file_results:
        if res.diff and diff_count < 5:
            lines.append(f"### `{res.file_path}`")
            lines.append("")
            lines.append("```diff")
            lines.append(res.diff.rstrip("\n"))
            lines.append("```")
            lines.append("")
            diff_count += 1
    if diff_count == 0:
        lines.append("（本次运行无自动修复 diff）")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cst-fix",
        description="基于 LibCST 的开源 Python 代码异味检测与无损自动修复工具",
    )
    parser.add_argument("--version", action="version", version=f"cst-fix {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # scan
    p_scan = subparsers.add_parser("scan", help="扫描文件或目录中的代码异味")
    p_scan.add_argument("path", help="目标 Python 文件或目录路径")
    p_scan.add_argument("--rule", action="append", help="仅启用指定规则 ID，可重复传入")
    p_scan.add_argument(
        "--keep-docstring-pass",
        action="store_true",
        help="CSF005 保留仅包含 docstring + pass 的占位实现",
    )
    p_scan.add_argument("--db", help="将本次扫描结果写入指定 SQLite 数据库")
    p_scan.add_argument("--json", dest="json_out", help="导出 JSON 报告路径")
    p_scan.add_argument("--md", dest="md_out", help="导出 Markdown 报告路径")
    p_scan.add_argument("--sarif", dest="sarif_out", help="导出 SARIF 2.1.0 报告路径")

    # fix
    p_fix = subparsers.add_parser("fix", help="自动修复可修复的代码异味")
    p_fix.add_argument("path", help="目标 Python 文件或目录路径")
    p_fix.add_argument("--rule", action="append", help="仅启用指定规则 ID，可重复传入")
    p_fix.add_argument(
        "--keep-docstring-pass",
        action="store_true",
        help="CSF005 保留仅包含 docstring + pass 的占位实现",
    )
    mode_group = p_fix.add_mutually_exclusive_group()
    mode_group.add_argument("--dry-run", action="store_true", help="仅预览 unified diff（默认）")
    mode_group.add_argument("--apply", action="store_true", help="将修改直接写回原文件")
    p_fix.add_argument("--db", help="将本次修复记录写入指定 SQLite 数据库")
    p_fix.add_argument("--json", dest="json_out", help="导出 JSON 报告路径")
    p_fix.add_argument("--md", dest="md_out", help="导出 Markdown 报告路径")
    p_fix.add_argument("--sarif", dest="sarif_out", help="导出 SARIF 2.1.0 报告路径")

    # rules
    subparsers.add_parser("rules", help="列出全部内置检测/修复规则")

    # history
    p_hist = subparsers.add_parser("history", help="查看 SQLite 中保存的历史扫描记录")
    p_hist.add_argument("--db", default="cstfix_results.db", help="SQLite 数据库路径")
    p_hist.add_argument("--limit", type=int, default=10, help="显示最近记录条数")

    return parser


def _cmd_rules() -> int:
    print("内置规则列表：")
    for rule_id in sorted(RULE_REGISTRY):
        cls = RULE_REGISTRY[rule_id]
        mode = "检测+修复" if cls.fixable else "仅检测"
        print(f"  {rule_id} [{mode}] ({cls.name}) - {cls.description}")
    return 0


def _cmd_history(args: argparse.Namespace) -> int:
    storage = ResultStorage(args.db)
    runs = storage.list_runs(limit=args.limit)
    if not runs:
        print("暂无扫描记录。")
        return 0
    for run in runs:
        print(
            f"#{run['id']} {run['created_at']} | {run['target_path']} | "
            f"files={run['files_scanned']} issues={run['total_findings']} fixed={run['total_fixed']}"
        )
        stats = storage.get_rule_stats(run["id"])
        if stats:
            detail = ", ".join(f"{rid}:{cnt}" for rid, cnt, _ in stats)
            print(f"    规则明细: {detail}")
    return 0


def _cmd_scan_or_fix(args: argparse.Namespace) -> int:
    auto_fix = args.command == "fix"
    apply_changes = bool(auto_fix and args.apply)
    cfg = load_config(args.path)
    effective_rules = args.rule or cfg.rules
    effective_keep_pass = bool(args.keep_docstring_pass or cfg.keep_docstring_pass)
    summary = scan_path(
        args.path,
        rule_ids=effective_rules,
        auto_fix=auto_fix,
        apply=apply_changes,
        keep_docstring_pass=effective_keep_pass,
        rule_options=cfg.to_rule_options(),
        ignore_dirs=set(cfg.ignore_dirs) if cfg.ignore_dirs else None,
    )
    _print_summary_text(summary, show_diff=auto_fix and not apply_changes)

    if args.db:
        run_id = ResultStorage(args.db).save_summary(summary)
        print(f"\n已保存到 SQLite: {args.db} (run_id={run_id})")
    if args.json_out:
        _export_json(summary, Path(args.json_out))
        print(f"已导出 JSON 报告: {args.json_out}")
    if args.md_out:
        _export_markdown(summary, Path(args.md_out))
        print(f"已导出 Markdown 报告: {args.md_out}")
    if args.sarif_out:
        export_sarif(summary, Path(args.sarif_out))
        print(f"已导出 SARIF 报告: {args.sarif_out}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "rules":
        return _cmd_rules()
    if args.command == "history":
        return _cmd_history(args)
    if args.command in ("scan", "fix"):
        return _cmd_scan_or_fix(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
