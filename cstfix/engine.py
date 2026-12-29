"""核心扫描与无损修复引擎。"""

import ast
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Set

import libcst as cst
from libcst.metadata import MetadataWrapper

from cstfix.diff_utils import generate_unified_diff
from cstfix.models import FileResult, Finding, ScanSummary
from cstfix.rules import RULE_REGISTRY


DEFAULT_IGNORE_DIRS: Set[str] = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
    "build",
    "dist",
}


def resolve_rule_ids(rule_ids: Optional[Sequence[str]] = None) -> List[str]:
    """校验并返回有序的启用规则 ID 列表。"""
    if not rule_ids:
        return sorted(RULE_REGISTRY.keys())

    normalized = [r.strip().upper() for r in rule_ids if r.strip()]
    unknown = [r for r in normalized if r not in RULE_REGISTRY]
    if unknown:
        valid = ", ".join(sorted(RULE_REGISTRY.keys()))
        raise ValueError(f"未知规则 ID: {', '.join(unknown)}（可用规则: {valid}）")
    return normalized


def iter_python_files(target: Path, ignore_dirs: Set[str] | None = None) -> Iterable[Path]:
    """递归收集目录下的 Python 源文件。"""
    ignored = DEFAULT_IGNORE_DIRS if ignore_dirs is None else ignore_dirs
    if target.is_file():
        if target.suffix == ".py":
            yield target
        return

    for path in sorted(target.rglob("*.py")):
        if path.name.startswith("._") or any(part in ignored for part in path.parts):
            continue
        yield path


def analyze_source(
    source_code: str,
    file_path: str = "<string>",
    rule_ids: Optional[Sequence[str]] = None,
    auto_fix: bool = False,
    keep_docstring_pass: bool = False,
    rule_options: Optional[dict] = None,
) -> FileResult:
    """对单段 Python 源码执行逐规则检测与（可选）无损自动修复。"""
    result = FileResult(file_path=file_path, original_code=source_code, modified_code=source_code)
    selected_ids = resolve_rule_ids(rule_ids)
    current_code = source_code
    all_findings: List[Finding] = []
    merged_options = {"keep_docstring_pass": keep_docstring_pass}
    if rule_options:
        merged_options.update(rule_options)

    try:
        for rule_id in selected_ids:
            module = cst.parse_module(current_code)
            wrapper = MetadataWrapper(module)
            rule_cls = RULE_REGISTRY[rule_id]
            rule = rule_cls(file_path=file_path, auto_fix=auto_fix, options=merged_options)
            new_module = wrapper.visit(rule)
            all_findings.extend(rule.findings)
            if auto_fix and rule.fixable and new_module.code != current_code:
                # 每次改写后校验语法合法性，避免输出损坏代码
                ast.parse(new_module.code)
                current_code = new_module.code
    except Exception as exc:  # noqa: BLE001
        result.error = f"{type(exc).__name__}: {exc}"
        return result

    all_findings.sort(key=lambda f: (f.line, f.column, f.rule_id))
    result.findings = all_findings
    result.modified_code = current_code
    result.diff = generate_unified_diff(source_code, current_code, file_path)
    return result


def _aggregate_file_result(
    summary: ScanSummary,
    py_file: Path,
    file_res: FileResult,
    apply: bool,
    auto_fix: bool,
) -> None:
    if file_res.error:
        summary.files_with_errors += 1
    if file_res.findings:
        summary.files_with_issues += 1
        summary.total_findings += len(file_res.findings)
        for finding in file_res.findings:
            summary.rule_counts[finding.rule_id] = summary.rule_counts.get(finding.rule_id, 0) + 1
            if finding.fixed:
                summary.total_fixed += 1

    if apply and auto_fix and file_res.has_changes:
        py_file.write_text(file_res.modified_code, encoding="utf-8")
        file_res.applied = True
        summary.files_modified += 1

    summary.file_results.append(file_res)


def scan_path(
    target_path: str | Path,
    rule_ids: Optional[Sequence[str]] = None,
    auto_fix: bool = False,
    apply: bool = False,
    keep_docstring_pass: bool = False,
    rule_options: Optional[dict] = None,
    ignore_dirs: Optional[Set[str]] = None,
) -> ScanSummary:
    """扫描指定文件或目录，可选预览 diff 或直接写回修复结果。"""
    target = Path(target_path)
    if not target.exists():
        raise FileNotFoundError(f"目标路径不存在: {target}")

    effective_ignore = DEFAULT_IGNORE_DIRS | ignore_dirs if ignore_dirs else DEFAULT_IGNORE_DIRS
    summary = ScanSummary(target_path=str(target))
    for py_file in iter_python_files(target, ignore_dirs=effective_ignore):
        summary.files_scanned += 1
        try:
            original_code = py_file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            summary.files_with_errors += 1
            summary.file_results.append(
                FileResult(file_path=str(py_file), error=f"{type(exc).__name__}: {exc}")
            )
            continue

        file_res = analyze_source(
            original_code,
            file_path=str(py_file),
            rule_ids=rule_ids,
            auto_fix=auto_fix,
            keep_docstring_pass=keep_docstring_pass,
            rule_options=rule_options,
        )
        _aggregate_file_result(summary, py_file, file_res, apply=apply, auto_fix=auto_fix)

    return summary
