"""核心数据模型定义。"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class Finding:
    """单条代码异味检测结果。"""

    rule_id: str
    file_path: str
    line: int
    column: int
    severity: str  # "error" | "warning" | "info"
    message: str
    fixable: bool = False
    fixed: bool = False


@dataclass
class FileResult:
    """单个 Python 文件的扫描与修复结果。"""

    file_path: str
    findings: List[Finding] = field(default_factory=list)
    original_code: str = ""
    modified_code: str = ""
    diff: str = ""
    applied: bool = False
    error: Optional[str] = None

    @property
    def has_changes(self) -> bool:
        return bool(self.modified_code) and self.modified_code != self.original_code


@dataclass
class ScanSummary:
    """整次扫描任务的汇总统计。"""

    target_path: str
    files_scanned: int = 0
    files_with_issues: int = 0
    files_modified: int = 0
    files_with_errors: int = 0
    total_findings: int = 0
    total_fixed: int = 0
    rule_counts: dict = field(default_factory=dict)
    file_results: List[FileResult] = field(default_factory=list)
