"""CSF006: 检测过长函数与控制流嵌套过深的函数（仅检测提示）。"""

import libcst as cst
from libcst.metadata import PositionProvider

from cstfix.rules.base import BaseRule, register_rule


_CONTROL_FLOW_NODES = (
    cst.If,
    cst.For,
    cst.While,
    cst.Try,
    cst.With,
    cst.Match,
)


def _compute_max_nesting(node: cst.CSTNode, current_depth: int = 0) -> int:
    """递归计算函数体内的最大控制流嵌套深度（不进入嵌套函数/类定义）。"""
    max_depth = current_depth
    for child in node.children:
        if isinstance(child, (cst.FunctionDef, cst.ClassDef)):
            continue
        if isinstance(child, _CONTROL_FLOW_NODES):
            child_depth = _compute_max_nesting(child, current_depth + 1)
            if child_depth > max_depth:
                max_depth = child_depth
        else:
            child_depth = _compute_max_nesting(child, current_depth)
            if child_depth > max_depth:
                max_depth = child_depth
    return max_depth


@register_rule
class ComplexityRule(BaseRule):
    rule_id = "CSF006"
    name = "function-complexity"
    description = "检测行数过长或控制流嵌套过深的函数，建议拆分子函数或使用早返回"
    severity = "warning"
    fixable = False

    max_lines: int = 50
    max_nesting: int = 4

    def __init__(
        self,
        file_path: str = "<string>",
        auto_fix: bool = False,
        options: dict | None = None,
    ) -> None:
        super().__init__(file_path=file_path, auto_fix=auto_fix, options=options)
        self.max_lines = int(self.options.get("max_lines", self.max_lines))
        self.max_nesting = int(self.options.get("max_nesting", self.max_nesting))

    def leave_FunctionDef(
        self,
        original_node: cst.FunctionDef,
        updated_node: cst.FunctionDef,
    ) -> cst.FunctionDef:
        pos = self.get_metadata(PositionProvider, original_node)
        line_count = pos.end.line - pos.start.line + 1
        func_name = original_node.name.value

        if line_count > self.max_lines:
            self.add_finding(
                original_node,
                f"函数 '{func_name}' 长度为 {line_count} 行（超过阈值 {self.max_lines} 行）",
                fixed=False,
            )

        max_depth = _compute_max_nesting(original_node.body)
        if max_depth > self.max_nesting:
            self.add_finding(
                original_node,
                f"函数 '{func_name}' 最大控制流嵌套深度为 {max_depth}（超过阈值 {self.max_nesting}）",
                fixed=False,
            )

        return updated_node
