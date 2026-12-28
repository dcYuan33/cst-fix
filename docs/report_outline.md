# 大作业报告大纲（毕业设计结构）

## 封面与基本信息
- 题目：基于 LibCST 的开源 Python 项目代码异味检测与无损自动修复工具（`cst-fix`）
- 组员信息：姓名、学号、班级（1 人独立完成）
- GitHub 仓库链接：（创建并推送后填入）

## 1. 需求分析
- 背景与痛点：开源 Python 项目维护中常见的低级缺陷与风格异味；传统 `ast` 改写会丢失注释和排版
- 目标与功能需求：静态检测、无损修复、diff 预览、SQLite 记录与报告导出
- 非功能需求：不破坏原有注释/缩进、修复后语法 100% 可解析

## 2. 技术选型与总体设计
- `ast` vs `libcst` 对比（重点突出 Concrete Syntax Tree 无损特性）
- 系统分层架构：`cli` → `engine` → `rules`（`BaseRule` + 注册表）→ `diff_utils` / `storage`
- SQLite 数据库表设计：`scan_runs` 与 `findings`

## 3. 详细设计与关键实现
- `MetadataWrapper` 与 `PositionProvider` 行列号定位
- `CSF001`–`CSF006` 规则实现思路（重点写 `CSF004` 可变默认参数的 docstring 保护与守卫语句插入）
- 逐规则安全改写与 `ast.parse` 回归校验机制

## 4. 测试与开源仓库实测
- 单元测试设计与结果（`pytest -v` 截图与覆盖场景）
- 对 `click`、`requests` 等真实开源仓库的扫描统计（规则分布图）
- 典型无损修复 `diff` 展示与人工抽检误报分析

## 5. 总结与不足
- 已完成工作与收获
- 当前局限（如未做跨文件类型推断、未使用 import 分析等）与后续改进方向
