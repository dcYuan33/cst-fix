"""代码异味规则基类与注册表。"""

from typing import Dict, List, Type

import libcst as cst
from libcst.metadata import PositionProvider

from cstfix.models import Finding


class BaseRule(cst.CSTTransformer):
    """所有 LibCST 检测/修复规则的公共基类。"""

    METADATA_DEPENDENCIES = (PositionProvider,)

    rule_id: str = ""
    name: str = ""
    description: str = ""
    severity: str = "warning"
    fixable: bool = False

    def __init__(
        self,
        file_path: str = "<string>",
        auto_fix: bool = False,
        options: dict | None = None,
    ) -> None:
        super().__init__()
        self.file_path = file_path
        self.auto_fix = auto_fix and self.fixable
        self.options = options or {}
        self.findings: List[Finding] = []

    def add_finding(
        self,
        node: cst.CSTNode,
        message: str,
        fixed: bool = False,
        severity: str | None = None,
    ) -> None:
        """基于 PositionProvider 记录一条带精确行列号的检测结果。"""
        pos = self.get_metadata(PositionProvider, node)
        self.findings.append(
            Finding(
                rule_id=self.rule_id,
                file_path=self.file_path,
                line=pos.start.line,
                column=pos.start.column + 1,
                severity=severity or self.severity,
                message=message,
                fixable=self.fixable,
                fixed=fixed,
            )
        )


RULE_REGISTRY: Dict[str, Type[BaseRule]] = {}


def register_rule(cls: Type[BaseRule]) -> Type[BaseRule]:
    """类装饰器：将规则注册到全局 RULE_REGISTRY。"""
    if not cls.rule_id:
        raise ValueError(f"Rule {cls.__name__} must define rule_id")
    RULE_REGISTRY[cls.rule_id] = cls
    return cls
