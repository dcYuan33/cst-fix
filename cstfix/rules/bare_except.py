"""CSF003: 检测并自动修复裸 `except:` 为 `except Exception:`。"""

import libcst as cst

from cstfix.rules.base import BaseRule, register_rule


@register_rule
class BareExceptRule(BaseRule):
    rule_id = "CSF003"
    name = "bare-except"
    description = "裸 except 会捕获 KeyboardInterrupt/SystemExit 等基类异常，应显式指定 Exception"
    severity = "warning"
    fixable = True

    def leave_ExceptHandler(
        self,
        original_node: cst.ExceptHandler,
        updated_node: cst.ExceptHandler,
    ) -> cst.ExceptHandler:
        if original_node.type is not None:
            return updated_node

        self.add_finding(
            original_node,
            "检测到裸 'except:'，建议改为 'except Exception:'",
            fixed=self.auto_fix,
        )

        if not self.auto_fix:
            return updated_node

        return updated_node.with_changes(
            type=cst.Name("Exception"),
            whitespace_after_except=cst.SimpleWhitespace(" "),
        )
