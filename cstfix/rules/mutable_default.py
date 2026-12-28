"""CSF004: 检测并可选安全修复函数定义中的可变默认参数。"""

from typing import List, Tuple

import libcst as cst

from cstfix.rules.base import BaseRule, register_rule

_MUTABLE_CTORS = {
    "list",
    "dict",
    "set",
    "defaultdict",
    "deque",
    "OrderedDict",
    "Counter",
}


def _is_mutable_call(node: cst.Call) -> bool:
    if isinstance(node.func, cst.Name) and node.func.value in _MUTABLE_CTORS:
        return True
    if (
        isinstance(node.func, cst.Attribute)
        and isinstance(node.func.value, cst.Name)
        and node.func.value.value == "collections"
        and node.func.attr.value in _MUTABLE_CTORS
    ):
        return True
    return False


def _is_mutable_default(node: cst.BaseExpression | None) -> bool:
    """递归识别可变默认参数表达式（含常见容器构造器及嵌套在元组中的可变容器）。"""
    if node is None:
        return False
    if isinstance(node, (cst.List, cst.Dict, cst.Set)):
        return True
    if isinstance(node, cst.Call):
        return _is_mutable_call(node)
    if isinstance(node, cst.Tuple):
        return any(_is_mutable_default(elem.value) for elem in node.elements)
    return False


def _is_docstring_stmt(stmt: cst.BaseStatement) -> bool:
    return (
        isinstance(stmt, cst.SimpleStatementLine)
        and len(stmt.body) == 1
        and isinstance(stmt.body[0], cst.Expr)
        and isinstance(stmt.body[0].value, (cst.SimpleString, cst.ConcatenatedString))
    )


def _build_guard_stmt(param_name: str, default_expr: cst.BaseExpression) -> cst.If:
    return cst.If(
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


def _expand_simple_suite(suite: cst.SimpleStatementSuite) -> cst.IndentedBlock:
    """将单行函数体（SimpleStatementSuite）展开为多行 IndentedBlock。"""
    stmts: List[cst.BaseStatement] = [
        cst.SimpleStatementLine(body=[small_stmt]) for small_stmt in suite.body
    ]
    return cst.IndentedBlock(body=stmts)


@register_rule
class MutableDefaultRule(BaseRule):
    rule_id = "CSF004"
    name = "mutable-default-arg"
    description = "函数参数使用了可变默认值（list/dict/set 等），易导致多次调用共享状态"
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

        # 同时支持多行 IndentedBlock 与单行 SimpleStatementSuite
        if isinstance(updated_node.body, cst.SimpleStatementSuite):
            target_block = _expand_simple_suite(updated_node.body)
        elif isinstance(updated_node.body, cst.IndentedBlock):
            target_block = updated_node.body
        else:
            return updated_node.with_changes(params=new_params)

        guard_stmts = [_build_guard_stmt(name, expr) for name, expr in guards]
        body_stmts = list(target_block.body)
        insert_idx = 1 if body_stmts and _is_docstring_stmt(body_stmts[0]) else 0
        new_body_stmts = body_stmts[:insert_idx] + guard_stmts + body_stmts[insert_idx:]

        return updated_node.with_changes(
            params=new_params,
            body=target_block.with_changes(body=new_body_stmts),
        )
