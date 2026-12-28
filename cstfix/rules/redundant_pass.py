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


def _is_docstring_stmt(stmt: cst.BaseStatement) -> bool:
    return (
        isinstance(stmt, cst.SimpleStatementLine)
        and len(stmt.body) == 1
        and isinstance(stmt.body[0], cst.Expr)
        and isinstance(stmt.body[0].value, (cst.SimpleString, cst.ConcatenatedString))
    )


@register_rule
class RedundantPassRule(BaseRule):
    rule_id = "CSF005"
    name = "redundant-pass"
    description = "代码块已包含其他语句时，其中的 pass 语句属于冗余代码（支持 --keep-docstring-pass 保留空实现占位）"
    severity = "info"
    fixable = True

    def __init__(
        self,
        file_path: str = "<string>",
        auto_fix: bool = False,
        options: dict | None = None,
    ) -> None:
        super().__init__(file_path=file_path, auto_fix=auto_fix, options=options)
        self.keep_docstring_pass = bool(self.options.get("keep_docstring_pass", False))

    def leave_IndentedBlock(
        self,
        original_node: cst.IndentedBlock,
        updated_node: cst.IndentedBlock,
    ) -> cst.IndentedBlock:
        if len(original_node.body) < 2 or len(updated_node.body) < 2:
            return updated_node

        # 可选保留仅由 docstring + pass 组成的钩子/抽象方法占位实现
        if (
            self.keep_docstring_pass
            and len(original_node.body) == 2
            and _is_docstring_stmt(original_node.body[0])
            and _is_standalone_pass(original_node.body[1])
        ):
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
