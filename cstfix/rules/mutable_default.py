"""CSF004: 检测并可选安全修复函数定义中的可变默认参数。"""

from typing import List, Tuple

import libcst as cst

from cstfix.rules.base import BaseRule, register_rule


def _is_mutable_default(node: cst.BaseExpression | None) -> bool:
    if node is None:
        return False
    if isinstance(node, (cst.List, cst.Dict, cst.Set)):
        return True
    if (
        isinstance(node, cst.Call)
        and isinstance(node.func, cst.Name)
        and node.func.value in ("list", "dict", "set")
    ):
        return True
    return False


def _is_docstring_stmt(stmt: cst.BaseStatement) -> bool:
    return (
        isinstance(stmt, cst.SimpleStatementLine)
        and len(stmt.body) == 1
        and isinstance(stmt.body[0], cst.Expr)
        and isinstance(stmt.body[0].value, (cst.SimpleString, cst.ConcatenatedString))
    )


@register_rule
class MutableDefaultRule(BaseRule):
    rule_id = "CSF004"
    name = "mutable-default-arg"
    description = "函数参数使用了可变默认值（list/dict/set），易导致多次调用共享状态"
    severity = "error"
    fixable = True

    def _rewrite_params(
        self,
        orig_params: Tuple[cst.Param, ...],
        upd_params: Tuple[cst.Param, ...],
    ) -> Tuple[Tuple[cst.Param, ...], List[Tuple[str, cst.BaseExpression]]]:
        new_params: List[cst.Param] = []
        guards: List[Tuple[str, cst.BaseExpression]] = []

        for orig_p, upd_p in zip(orig_params, upd_params):
            if _is_mutable_default(orig_p.default):
                assert upd_p.default is not None
                param_name = orig_p.name.value
                self.add_finding(
                    orig_p.default,
                    f"参数 '{param_name}' 使用了可变默认参数，建议改为 None 并在函数体内初始化",
                    fixed=self.auto_fix,
                )
                if self.auto_fix:
                    guards.append((param_name, upd_p.default))
                    new_params.append(upd_p.with_changes(default=cst.Name("None")))
                else:
                    new_params.append(upd_p)
            else:
                new_params.append(upd_p)

        return tuple(new_params), guards

    def leave_FunctionDef(
        self,
        original_node: cst.FunctionDef,
        updated_node: cst.FunctionDef,
    ) -> cst.FunctionDef:
        new_pos, guards_pos = self._rewrite_params(
            original_node.params.params,
            updated_node.params.params,
        )
        new_kw, guards_kw = self._rewrite_params(
            original_node.params.kwonly_params,
            updated_node.params.kwonly_params,
        )
        guards = guards_pos + guards_kw

        if not self.auto_fix or not guards:
            return updated_node

        new_params = updated_node.params.with_changes(
            params=new_pos,
            kwonly_params=new_kw,
        )

        # 仅对多行 IndentedBlock 自动插入初始化守卫语句，避免破坏单行函数体
        if not isinstance(updated_node.body, cst.IndentedBlock):
            return updated_node.with_changes(params=new_params)

        guard_stmts: List[cst.BaseStatement] = []
        for param_name, default_expr in guards:
            guard_stmt = cst.If(
                test=cst.Comparison(
                    left=cst.Name(param_name),
                    comparisons=[
                        cst.ComparisonTarget(
                            operator=cst.Is(),
                            comparator=cst.Name("None"),
                        )
                    ],
                ),
                body=cst.IndentedBlock(
                    body=[
                        cst.SimpleStatementLine(
                            body=[
                                cst.Assign(
                                    targets=[cst.AssignTarget(target=cst.Name(param_name))],
                                    value=default_expr,
                                )
                            ]
                        )
                    ]
                ),
            )
            guard_stmts.append(guard_stmt)

        body_stmts = list(updated_node.body.body)
        insert_idx = 1 if body_stmts and _is_docstring_stmt(body_stmts[0]) else 0
        new_body_stmts = body_stmts[:insert_idx] + guard_stmts + body_stmts[insert_idx:]

        return updated_node.with_changes(
            params=new_params,
            body=updated_node.body.with_changes(body=new_body_stmts),
        )
