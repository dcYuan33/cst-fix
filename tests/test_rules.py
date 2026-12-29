"""cst-fix 核心规则与引擎的 pytest 单元测试。"""

import ast
from pathlib import Path

from cstfix.engine import analyze_source, scan_path
from cstfix.storage import ResultStorage


FIXTURE_FILE = Path(__file__).parent / "fixtures" / "sample_smells.py"


def test_csf001_none_comparison_preserves_comments():
    src = "def f(x):\n    # keep header comment\n    if x == None:  # inline note\n        return x != None\n"
    res = analyze_source(src, rule_ids=["CSF001"], auto_fix=True)
    assert res.error is None
    assert len(res.findings) == 2
    assert "x is None" in res.modified_code
    assert "x is not None" in res.modified_code
    assert "# keep header comment" in res.modified_code
    assert "# inline note" in res.modified_code
    ast.parse(res.modified_code)


def test_csf002_bool_comparison():
    src = "def f(flag):\n    return flag == True and flag != False\n"
    res = analyze_source(src, rule_ids=["CSF002"], auto_fix=True)
    assert res.error is None
    assert len(res.findings) == 2
    assert "flag is True" in res.modified_code
    assert "flag is not False" in res.modified_code
    ast.parse(res.modified_code)


def test_csf003_bare_except():
    src = "try:\n    x = 1\nexcept:  # swallow\n    x = 0\n"
    res = analyze_source(src, rule_ids=["CSF003"], auto_fix=True)
    assert res.error is None
    assert len(res.findings) == 1
    assert "except Exception:  # swallow" in res.modified_code
    ast.parse(res.modified_code)


def test_csf004_mutable_default_arg_keeps_docstring():
    src = (
        "def add(item, items=[]):\n"
        '    """Add an item."""\n'
        "    items.append(item)\n"
        "    return items\n"
    )
    res = analyze_source(src, rule_ids=["CSF004"], auto_fix=True)
    assert res.error is None
    assert len(res.findings) == 1
    assert "def add(item, items=None):" in res.modified_code
    assert '"""Add an item."""' in res.modified_code
    assert "if items is None:" in res.modified_code
    assert "items = []" in res.modified_code
    # docstring 仍应位于函数体第一条语句
    tree = ast.parse(res.modified_code)
    func = tree.body[0]
    assert ast.get_docstring(func) == "Add an item."


def test_csf005_redundant_pass_only_in_non_empty_block():
    src = (
        "def keep_empty():\n"
        "    pass\n\n"
        "def drop_redundant(x):\n"
        "    pass\n"
        "    return x\n"
    )
    res = analyze_source(src, rule_ids=["CSF005"], auto_fix=True)
    assert res.error is None
    assert len(res.findings) == 1
    assert "def keep_empty():\n    pass" in res.modified_code
    assert "def drop_redundant(x):\n    return x" in res.modified_code
    ast.parse(res.modified_code)


def test_csf006_complexity_detection():
    src = FIXTURE_FILE.read_text(encoding="utf-8")
    res = analyze_source(src, rule_ids=["CSF006"], auto_fix=False)
    assert res.error is None
    assert any("deeply_nested" in f.message for f in res.findings)
    assert not res.has_changes


def test_no_false_positive_in_strings_and_comments():
    src = (
        "# x == None inside comment\n"
        'msg = "if x == None: except: pass"\n'
        "def ok(x=None):\n"
        "    return x is None\n"
    )
    res = analyze_source(src, auto_fix=False)
    assert res.error is None
    assert res.findings == []


def test_scan_and_sqlite_storage(tmp_path: Path):
    db_path = tmp_path / "results.db"
    summary = scan_path(FIXTURE_FILE, auto_fix=True, apply=False)
    assert summary.files_scanned == 1
    assert summary.files_with_issues == 1
    assert summary.total_findings >= 6

    storage = ResultStorage(str(db_path))
    run_id = storage.save_summary(summary)
    runs = storage.list_runs()
    assert len(runs) == 1
    assert runs[0]["id"] == run_id

    stats = storage.get_rule_stats(run_id)
    rule_ids = {rid for rid, _, _ in stats}
    assert {"CSF001", "CSF002", "CSF003", "CSF004", "CSF005", "CSF006"}.issubset(rule_ids)


def test_csf007_unused_import_and_dunder_all():
    src = (
        "from __future__ import annotations\n"
        "import os, sys\n"
        "import json as j\n"
        "from pathlib import Path, PurePath\n"
        '__all__ = ["PurePath"]\n'
        'print(os.getcwd(), Path("."), j.dumps({}))\n'
    )
    res = analyze_source(src, rule_ids=["CSF007"], auto_fix=True)
    assert res.error is None
    assert len(res.findings) == 1
    assert "sys" in res.findings[0].message
    assert "import os" in res.modified_code
    assert "sys" not in res.modified_code
    assert "PurePath" in res.modified_code
    assert "from __future__ import annotations" in res.modified_code
    ast.parse(res.modified_code)


def test_csf007_removes_entire_unused_import_line():
    src = "import re\n\ndef greet():\n    return 'hi'\n"
    res = analyze_source(src, rule_ids=["CSF007"], auto_fix=True)
    assert res.error is None
    assert len(res.findings) == 1
    assert "import re" not in res.modified_code
    assert "def greet():" in res.modified_code
    ast.parse(res.modified_code)


def test_csf007_skips_init_reexports():
    src = "from .core import Helper\n"
    res = analyze_source(src, file_path="pkg/__init__.py", rule_ids=["CSF007"], auto_fix=True)
    assert res.error is None
    assert res.findings == []
    assert not res.has_changes


def test_csf004_single_line_body_and_nested_defaults():
    src = (
        "def single(x, items=[]): return items + [x]\n"
        "def nested(cfg=([], {})):\n"
        "    return cfg\n"
    )
    res = analyze_source(src, rule_ids=["CSF004"], auto_fix=True)
    assert res.error is None
    assert len(res.findings) == 2
    assert "def single(x, items=None):" in res.modified_code
    assert "if items is None:" in res.modified_code
    assert "items = []" in res.modified_code
    assert "return items + [x]" in res.modified_code
    assert "def nested(cfg=None):" in res.modified_code
    assert "if cfg is None:" in res.modified_code
    assert "cfg = ([], {})" in res.modified_code
    ast.parse(res.modified_code)


def test_csf005_keep_docstring_pass_option():
    src = (
        "def hook(req):\n"
        '    """Override to customize request."""\n'
        "    pass\n\n"
        "def extra_pass(x):\n"
        "    pass\n"
        "    return x\n"
    )
    # 默认模式：两处都会被报告并移除
    res_default = analyze_source(src, rule_ids=["CSF005"], auto_fix=True)
    assert res_default.error is None
    assert len(res_default.findings) == 2

    # 开启 keep_docstring_pass：仅移除 extra_pass 中的冗余 pass，保留 docstring + pass
    res_keep = analyze_source(
        src,
        rule_ids=["CSF005"],
        auto_fix=True,
        keep_docstring_pass=True,
    )
    assert res_keep.error is None
    assert len(res_keep.findings) == 1
    assert '"""Override to customize request."""\n    pass' in res_keep.modified_code
    assert "def extra_pass(x):\n    return x" in res_keep.modified_code
    ast.parse(res_keep.modified_code)


def test_csf007_respects_type_checking_and_string_annotations():
    src = (
        "from typing import TYPE_CHECKING\n"
        "from pathlib import Path\n"
        "import unused_mod\n"
        "if TYPE_CHECKING:\n"
        "    from collections.abc import Sequence\n"
        'def load(p: "Path") -> None:\n'
        "    return None\n"
    )
    res = analyze_source(src, rule_ids=["CSF007"], auto_fix=True)
    assert res.error is None
    assert len(res.findings) == 1
    assert "unused_mod" in res.findings[0].message
    assert "from pathlib import Path" in res.modified_code
    assert "from collections.abc import Sequence" in res.modified_code
    assert "unused_mod" not in res.modified_code
    ast.parse(res.modified_code)


def test_pyproject_config_and_custom_complexity_thresholds(tmp_path: Path):
    from cstfix.config import load_config

    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        "[tool.cst-fix]\n"
        'rules = ["CSF006"]\n'
        "max_lines = 5\n"
        "max_nesting = 1\n"
        "keep_docstring_pass = true\n"
        'ignore_dirs = ["generated"]\n',
        encoding="utf-8",
    )
    cfg = load_config(tmp_path)
    assert cfg.rules == ["CSF006"]
    assert cfg.max_lines == 5
    assert cfg.max_nesting == 1
    assert cfg.keep_docstring_pass is True
    assert cfg.ignore_dirs == ["generated"]

    src = (
        "def shallow(x):\n"
        "    if x:\n"
        "        if x > 1:\n"
        "            return 1\n"
        "    return 0\n"
    )
    res = analyze_source(src, rule_ids=cfg.rules, rule_options=cfg.to_rule_options())
    assert res.error is None
    assert len(res.findings) == 1
    assert "嵌套深度" in res.findings[0].message


def test_sarif_export_schema(tmp_path: Path):
    import json
    from cstfix.sarif import export_sarif

    summary = scan_path(FIXTURE_FILE, auto_fix=False)
    sarif_path = tmp_path / "results.sarif"
    export_sarif(summary, sarif_path)

    data = json.loads(sarif_path.read_text(encoding="utf-8"))
    assert data["version"] == "2.1.0"
    assert len(data["runs"]) == 1
    driver = data["runs"][0]["tool"]["driver"]
    assert driver["name"] == "cst-fix"
    assert len(driver["rules"]) == 7
    results = data["runs"][0]["results"]
    assert len(results) == summary.total_findings
    first_loc = results[0]["locations"][0]["physicalLocation"]
    assert first_loc["region"]["startLine"] >= 1
    assert first_loc["region"]["startColumn"] >= 1
