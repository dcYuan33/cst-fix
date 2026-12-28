"""从 pyproject.toml 的 [tool.cst-fix] 节点加载集中配置。"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

try:
    import tomllib
except ImportError:  # pragma: no cover - Python < 3.11 fallback
    tomllib = None  # type: ignore[assignment]


@dataclass
class CstFixConfig:
    """cst-fix 项目级配置。"""

    rules: Optional[List[str]] = None
    max_lines: int = 50
    max_nesting: int = 4
    keep_docstring_pass: bool = False
    ignore_dirs: List[str] = field(default_factory=list)

    def to_rule_options(self) -> Dict[str, object]:
        return {
            "keep_docstring_pass": self.keep_docstring_pass,
            "max_lines": self.max_lines,
            "max_nesting": self.max_nesting,
        }


def find_pyproject(start_path: Path | None = None) -> Optional[Path]:
    """从目标路径向上查找最近的 pyproject.toml。"""
    current = (start_path or Path.cwd()).resolve()
    if current.is_file():
        current = current.parent
    for directory in (current, *current.parents):
        candidate = directory / "pyproject.toml"
        if candidate.is_file():
            return candidate
    return None


def load_config(target_path: str | Path | None = None) -> CstFixConfig:
    """读取 [tool.cst-fix] 配置；文件缺失或未配置时返回默认值。"""
    if tomllib is None:
        return CstFixConfig()

    start = Path(target_path) if target_path is not None else Path.cwd()
    pyproject = find_pyproject(start)
    if pyproject is None:
        return CstFixConfig()

    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return CstFixConfig()

    section = data.get("tool", {}).get("cst-fix")
    if not isinstance(section, dict):
        return CstFixConfig()

    raw_rules = section.get("rules")
    rules = [str(r) for r in raw_rules] if isinstance(raw_rules, list) else None

    raw_ignore = section.get("ignore_dirs", [])
    ignore_dirs = [str(d) for d in raw_ignore] if isinstance(raw_ignore, list) else []

    return CstFixConfig(
        rules=rules,
        max_lines=int(section.get("max_lines", 50)),
        max_nesting=int(section.get("max_nesting", 4)),
        keep_docstring_pass=bool(section.get("keep_docstring_pass", False)),
        ignore_dirs=ignore_dirs,
    )
