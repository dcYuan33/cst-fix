"""CSF007: 基于 LibCST ScopeProvider 检测并安全移除未使用的 import 语句。"""

import re
from typing import List, Set

import libcst as cst
from libcst.metadata import ImportAssignment, PositionProvider, ScopeProvider

from cstfix.rules.base import BaseRule, register_rule

_IDENT_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")


def _is_type_checking_guard(test: cst.BaseExpression) -> bool:
    """识别 `if TYPE_CHECKING:` 或 `if typing.TYPE_CHECKING:` 条件块。"""
    if isinstance(test, cst.Name) and test.value == "TYPE_CHECKING":
        return True
    if (
        isinstance(test, cst.Attribute)
        and isinstance(test.value, cst.Name)
        and test.value.value == "typing"
        and test.attr.value == "TYPE_CHECKING"
    ):
        return True
    return False


def _collect_string_annotation_names(module: cst.Module) -> Set[str]:
    """收集类型注解字符串（如 `x: \"Path\"` 或 `-> \"list[Foo]\"`）中引用的标识符。"""
    refs: Set[str] = set()

    class _AnnotationCollector(cst.CSTVisitor):
        def visit_Annotation(self, node: cst.Annotation) -> bool:
            for str_node in _iter_simple_strings(node.annotation):
                val = str_node.evaluated_value
                if isinstance(val, str):
                    refs.update(_IDENT_RE.findall(val))
            return False

    def _iter_simple_strings(expr: cst.CSTNode):
        if isinstance(expr, cst.SimpleString):
            yield expr
            return
        for child in expr.children:
            yield from _iter_simple_strings(child)

    module.visit(_AnnotationCollector())
    return refs


def _extract_all_strings(small: cst.BaseSmallStatement) -> Set[str]:
    if not isinstance(small, cst.Assign):
        return set()
    is_all = any(
        isinstance(t.target, cst.Name) and t.target.value == "__all__"
        for t in small.targets
    )
    if not is_all or not isinstance(small.value, (cst.List, cst.Tuple, cst.Set)):
        return set()
    exported: Set[str] = set()
    for elem in small.value.elements:
        if isinstance(elem.value, cst.SimpleString):
            raw = elem.value.evaluated_value
            if isinstance(raw, str):
                exported.add(raw)
    return exported


def _collect_dunder_all(module: cst.Module) -> Set[str]:
    """提取模块顶层 `__all__ = [...]` / `(...)` 中显式导出的符号名。"""
    exported: Set[str] = set()
    for stmt in module.body:
        if not isinstance(stmt, cst.SimpleStatementLine):
            continue
        for small in stmt.body:
            exported.update(_extract_all_strings(small))
    return exported


def _alias_bound_name(alias: cst.ImportAlias) -> str | None:
    """获取单个 ImportAlias 绑定到当前作用域的顶层名称。"""
    if isinstance(alias.name, cst.Name) and alias.name.value == "*":
        return None
    if alias.asname is not None and isinstance(alias.asname.name, cst.Name):
        return alias.asname.name.value
    # 对于 `import a.b.c`，无 as 别名时实际绑定的是根包名 `a`
    name_node = alias.name
    while isinstance(name_node, cst.Attribute):
        name_node = name_node.value
    if isinstance(name_node, cst.Name):
        return name_node.value
    return None


def _is_future_import(node: cst.ImportFrom) -> bool:
    return isinstance(node.module, cst.Name) and node.module.value == "__future__"


def _strip_last_comma(aliases: List[cst.ImportAlias]) -> List[cst.ImportAlias]:
    if not aliases:
        return aliases
    last = aliases[-1]
    if last.comma is not cst.MaybeSentinel.DEFAULT:
        aliases[-1] = last.with_changes(comma=cst.MaybeSentinel.DEFAULT)
    return aliases


@register_rule
class UnusedImportRule(BaseRule):
    rule_id = "CSF007"
    name = "unused-import"
    description = "基于 ScopeProvider 检测当前作用域中未被引用的 import 语句（支持 TYPE_CHECKING 与字符串注解豁免）"
    severity = "warning"
    fixable = True

    METADATA_DEPENDENCIES = (PositionProvider, ScopeProvider)

    def __init__(
        self,
        file_path: str = "<string>",
        auto_fix: bool = False,
        options: dict | None = None,
    ) -> None:
        super().__init__(file_path=file_path, auto_fix=auto_fix, options=options)
        self._protected_names: Set[str] = set()
        self._type_checking_depth: int = 0
        self._skip_reexport_file: bool = file_path.endswith("__init__.py")

    def visit_Module(self, node: cst.Module) -> bool:
        if self._skip_reexport_file:
            return False
        self._protected_names = _collect_dunder_all(node) | _collect_string_annotation_names(node)
        return True

    def visit_If(self, node: cst.If) -> bool:
        if _is_type_checking_guard(node.test):
            self._type_checking_depth += 1
        return True

    def leave_If(self, original_node: cst.If, updated_node: cst.If) -> cst.BaseStatement:
        if _is_type_checking_guard(original_node.test):
            self._type_checking_depth -= 1
        return updated_node

    def _unused_names_for_stmt(self, stmt_node: cst.Import | cst.ImportFrom) -> Set[str]:
        scope = self.get_metadata(ScopeProvider, stmt_node, default=None)
        if scope is None:
            return set()
        unused: Set[str] = set()
        for assignment in scope.assignments:
            if not isinstance(assignment, ImportAssignment):
                continue
            if assignment.node is not stmt_node:
                continue
            if assignment.name in self._protected_names:
                continue
            if len(assignment.references) == 0:
                unused.add(assignment.name)
        return unused

    def _process_aliases(
        self,
        orig_stmt: cst.Import | cst.ImportFrom,
        upd_stmt: cst.Import | cst.ImportFrom,
        orig_aliases: tuple[cst.ImportAlias, ...],
        upd_aliases: tuple[cst.ImportAlias, ...],
    ) -> cst.BaseSmallStatement | cst.RemovalSentinel:
        unused_names = self._unused_names_for_stmt(orig_stmt)
        if not unused_names:
            return upd_stmt

        kept: List[cst.ImportAlias] = []
        removed_any = False

        for orig_alias, upd_alias in zip(orig_aliases, upd_aliases):
            bound = _alias_bound_name(orig_alias)
            if bound and bound in unused_names:
                self.add_finding(
                    orig_alias,
                    f"未使用的导入 '{bound}'，建议移除以保持命名空间整洁",
                    fixed=self.auto_fix,
                )
                if self.auto_fix:
                    removed_any = True
                    continue
            kept.append(upd_alias)

        if not removed_any:
            return upd_stmt
        if not kept:
            return cst.RemoveFromParent()
        return upd_stmt.with_changes(names=_strip_last_comma(kept))

    def leave_Import(
        self,
        original_node: cst.Import,
        updated_node: cst.Import,
    ) -> cst.BaseSmallStatement | cst.RemovalSentinel:
        if self._skip_reexport_file or self._type_checking_depth > 0:
            return updated_node
        return self._process_aliases(
            original_node, updated_node, original_node.names, updated_node.names
        )

    def leave_ImportFrom(
        self,
        original_node: cst.ImportFrom,
        updated_node: cst.ImportFrom,
    ) -> cst.BaseSmallStatement | cst.RemovalSentinel:
        if (
            self._skip_reexport_file
            or self._type_checking_depth > 0
            or _is_future_import(original_node)
        ):
            return updated_node
        if isinstance(original_node.names, cst.ImportStar):
            return updated_node
        return self._process_aliases(
            original_node, updated_node, original_node.names, updated_node.names
        )
