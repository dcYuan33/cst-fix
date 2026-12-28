"""CSF002: 检测并自动修复 `== True` / `!= False` 等显式布尔比较。"""

import libcst as cst

from cstfix.rules.base import BaseRule, register_rule


def _is_bool_name(node: cst.BaseExpression) -> bool:
    return isinstance(node, cst.Name) and node.value in ("True", "False")


@register_rule
class BoolComparisonRule(BaseRule):
    rule_id = "CSF002"
    name = "bool-comparison"
    description = "避免使用 == / != 直接比较 True / False，建议改为 is / is not"
    severity = "info"
    fixable = True

    def leave_Comparison(
        self,
        original_node: cst.Comparison,
        updated_node: cst.Comparison,
    ) -> cst.BaseExpression:
        if len(updated_node.comparisons) != 1:
            return updated_node

        orig_target = original_node.comparisons[0]
        target = updated_node.comparisons[0]
        if not isinstance(orig_target.operator, (cst.Equal, cst.NotEqual)):
            return updated_node

        left_is_bool = _is_bool_name(original_node.left)
        right_is_bool = _is_bool_name(orig_target.comparator)
        if not (left_is_bool or right_is_bool):
            return updated_node

        is_eq = isinstance(orig_target.operator, cst.Equal)
        found_op = "==" if is_eq else "!="
        expected = "is" if is_eq else "is not"

        # 改写为 is / is not 可严格保留 int 与 Optional[bool] 的原有语义
        self.add_finding(
            original_node,
            f"与布尔常量比较使用了 '{found_op}'，建议改为 '{expected}'（或直接判断真值）",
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
