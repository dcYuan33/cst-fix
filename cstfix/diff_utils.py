"""Unified diff 生成工具。"""

import difflib


def generate_unified_diff(
    original_code: str,
    modified_code: str,
    file_path: str,
) -> str:
    """为改写前后的源码生成标准 unified diff 文本。"""
    if original_code == modified_code:
        return ""

    orig_lines = original_code.splitlines(keepends=True)
    mod_lines = modified_code.splitlines(keepends=True)

    diff_lines = difflib.unified_diff(
        orig_lines,
        mod_lines,
        fromfile=f"a/{file_path}",
        tofile=f"b/{file_path}",
    )
    return "".join(diff_lines)
