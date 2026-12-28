"""规则包导出，导入时自动完成全部规则注册。"""

from cstfix.rules.base import RULE_REGISTRY, BaseRule
from cstfix.rules import (  # noqa: F401
    bare_except,
    bool_cmp,
    complexity,
    mutable_default,
    none_cmp,
    redundant_pass,
    unused_import,
)

__all__ = ["BaseRule", "RULE_REGISTRY"]
