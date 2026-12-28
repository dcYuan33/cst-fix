"""CSF001: 检测并自动修复 `== None` / `!= None` 为 `is None` / `is not None`。"""

import libcst as cst

from cstfix.rules.base import BaseRule, register_rule


def _is_none_name(node: cst.BaseExpression) -> bool:
    return isinstance(node, cst.Name) and node.value == "None"


@register_rule
class NoneComparisonRule(BaseRule):
    rule_id = "CSF001"
    name = "none-comparison"
    description = "与 None 比较时应使用 is / is not，而非 == / !="
    severity = "warning"
    fixable = True

    def leave_Comparison(
        self,
        original_node: cst.Comparison,
        updated_node: cst.Comparison,
    ) -> cst.BaseExpression:
        if len(updated_node.comparisons) != 1:
            return updated_node

        target = updated_node.comparisons[0]
        orig_target = original_node.comparisons[0]
        if not isinstance(orig_target.operator, (cst.Equal, cst.NotEqual)):
            return updated_node

        left_is_none = _is_none_name(original_node.left)
        right_is_none = _is_none_name(orig_target.comparator)
        if not (left_is_none or right_is_none):
            return updated_node

        is_eq = isinstance(orig_target.operator, cst.Equal)
        expected = "is" if is_eq else "is not"
        found_op = "==" if is_eq else "!="

        self.add_finding(
            original_node,
            f"与 None 比较使用了 '{found_op}'，建议改为 '{expected}'",
            fixed=self.auto_fix,
        )

        if not self.auto_fix:
            return updated_node

        new_op = (
            cst.Is(
                whitespace_before=target.operator.whitespace_before,
                whitespace_after=target.operator.whitespace_after,
            )
            if is_eq
            else cst.IsNot(
                whitespace_before=target.operator.whitespace_before,
                whitespace_after=target.operator.whitespace_after,
            )
        )
        new_target = target.with_changes(operator=new_op)
        return updated_node.with_changes(comparisons=[new_target])
