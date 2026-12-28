"""CSF005: 检测并自动移除非空代码块中的冗余 `pass` 语句。"""

from typing import List

import libcst as cst

from cstfix.rules.base import BaseRule, register_rule


def _is_standalone_pass(stmt: cst.BaseStatement) -> bool:
    return (
        isinstance(stmt, cst.SimpleStatementLine)
        and len(stmt.body) == 1
        and isinstance(stmt.body[0], cst.Pass)
    )


@register_rule
class RedundantPassRule(BaseRule):
    rule_id = "CSF005"
    name = "redundant-pass"
    description = "代码块已包含其他语句时，其中的 pass 语句属于冗余代码"
    severity = "info"
    fixable = True

    def leave_IndentedBlock(
        self,
        original_node: cst.IndentedBlock,
        updated_node: cst.IndentedBlock,
    ) -> cst.IndentedBlock:
        if len(original_node.body) < 2 or len(updated_node.body) < 2:
            return updated_node

        kept_stmts: List[cst.BaseStatement] = []
        removed_any = False

        for orig_stmt, upd_stmt in zip(original_node.body, updated_node.body):
            if _is_standalone_pass(orig_stmt) and _is_standalone_pass(upd_stmt):
                self.add_finding(
                    orig_stmt,
                    "代码块已包含其他有效语句，建议移除冗余的 'pass'",
                    fixed=self.auto_fix,
                )
                if self.auto_fix:
                    removed_any = True
                    continue
            kept_stmts.append(upd_stmt)

        if not removed_any or not kept_stmts:
            return updated_node

        return updated_node.with_changes(body=kept_stmts)
