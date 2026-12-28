"""SQLite 扫描结果持久化存储模块。"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

from cstfix.models import ScanSummary


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS scan_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    target_path TEXT NOT NULL,
    files_scanned INTEGER NOT NULL,
    files_with_issues INTEGER NOT NULL,
    files_modified INTEGER NOT NULL,
    total_findings INTEGER NOT NULL,
    total_fixed INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    rule_id TEXT NOT NULL,
    file_path TEXT NOT NULL,
    line INTEGER NOT NULL,
    column_num INTEGER NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    fixable INTEGER NOT NULL,
    fixed INTEGER NOT NULL,
    FOREIGN KEY (run_id) REFERENCES scan_runs(id)
);

CREATE INDEX IF NOT EXISTS idx_findings_run_id ON findings(run_id);
CREATE INDEX IF NOT EXISTS idx_findings_rule_id ON findings(rule_id);
"""


class ResultStorage:
    """管理扫描运行记录与检测结果的 SQLite 数据库。"""

    def __init__(self, db_path: str = "cstfix_results.db") -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def save_summary(self, summary: ScanSummary) -> int:
        """保存一次扫描汇总及全部明细，返回 run_id。"""
        self.init_db()
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO scan_runs (
                    created_at, target_path, files_scanned,
                    files_with_issues, files_modified,
                    total_findings, total_fixed
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    summary.target_path,
                    summary.files_scanned,
                    summary.files_with_issues,
                    summary.files_modified,
                    summary.total_findings,
                    summary.total_fixed,
                ),
            )
            run_id = int(cursor.lastrowid)

            rows = []
            for file_res in summary.file_results:
                for finding in file_res.findings:
                    rows.append(
                        (
                            run_id,
                            finding.rule_id,
                            finding.file_path,
                            finding.line,
                            finding.column,
                            finding.severity,
                            finding.message,
                            int(finding.fixable),
                            int(finding.fixed),
                        )
                    )

            if rows:
                conn.executemany(
                    """
                    INSERT INTO findings (
                        run_id, rule_id, file_path, line, column_num,
                        severity, message, fixable, fixed
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    rows,
                )

        return run_id

    def list_runs(self, limit: int = 10) -> List[Dict]:
        """查询最近的扫描记录。"""
        self.init_db()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM scan_runs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_rule_stats(self, run_id: int) -> List[Tuple[str, int, int]]:
        """按规则统计指定 run_id 的命中数与已修复数。"""
        self.init_db()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT rule_id, COUNT(*) AS total, SUM(fixed) AS fixed_count
                FROM findings
                WHERE run_id = ?
                GROUP BY rule_id
                ORDER BY total DESC, rule_id ASC
                """,
                (run_id,),
            ).fetchall()
        return [(row["rule_id"], int(row["total"]), int(row["fixed_count"] or 0)) for row in rows]
