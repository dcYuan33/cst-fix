"""SARIF 2.1.0 报告导出模块，便于接入 GitHub Code Scanning。"""

import json
from pathlib import Path
from typing import Dict, List

from cstfix import __version__
from cstfix.models import ScanSummary
from cstfix.rules import RULE_REGISTRY

SARIF_SCHEMA = (
    "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/main/"
    "sarif-2.1/schema/sarif-schema-2.1.0.json"
)

_LEVEL_MAP = {
    "error": "error",
    "warning": "warning",
    "info": "note",
}


def _build_rules_metadata() -> List[Dict]:
    rules: List[Dict] = []
    for rule_id in sorted(RULE_REGISTRY):
        cls = RULE_REGISTRY[rule_id]
        rules.append(
            {
                "id": rule_id,
                "name": cls.name,
                "shortDescription": {"text": cls.description},
                "defaultConfiguration": {
                    "level": _LEVEL_MAP.get(cls.severity, "warning"),
                },
            }
        )
    return rules


def build_sarif_payload(summary: ScanSummary) -> Dict:
    """将 ScanSummary 转换为标准 SARIF 2.1.0 字典结构。"""
    results: List[Dict] = []
    for file_res in summary.file_results:
        for finding in file_res.findings:
            results.append(
                {
                    "ruleId": finding.rule_id,
                    "level": _LEVEL_MAP.get(finding.severity, "warning"),
                    "message": {"text": finding.message},
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {
                                    "uri": finding.file_path.replace("\\", "/"),
                                },
                                "region": {
                                    "startLine": finding.line,
                                    "startColumn": finding.column,
                                },
                            }
                        }
                    ],
                }
            )

    return {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "cst-fix",
                        "version": __version__,
                        "rules": _build_rules_metadata(),
                    }
                },
                "results": results,
            }
        ],
    }


def export_sarif(summary: ScanSummary, output_path: Path) -> None:
    """将 SARIF 2.1.0 报告写入目标文件。"""
    payload = build_sarif_payload(summary)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
