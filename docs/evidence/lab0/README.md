# 实验 0 图片与实测证据

运行批次：20261205T110908Z（UTC），即 2026-12-05 19:09:08（Asia/Singapore）。环境检查、基础流程与三个变式任务全部通过。

这些 JPEG 为浏览器对实际 stdout 展示页的截图，不冒充终端或 VS Code 界面。只对本机绝对路径脱敏，实验数据、距离、排序和数量保留原值。原始日志位于本地 labs/lab0/evidence，结构化脱敏摘要见 [results.json](results.json)。

| 图片 | 展示内容 | 原始展示页 |
| --- | --- | --- |
| [环境检查](environment.jpg) | Linux、Python、.venv、SDK 版本、检查通过 | [HTML](environment.html) |
| [基础流程](baseline.jpg) | dimension=3、None、初始 3 条、CRUD、过滤、查询排序与最终记录 | [HTML](baseline.html) |
| [任务一](task1_database.jpg) | database 查询向量成为第一名 | [HTML](task1_database.html) |
| [任务二](task2_banana.jpg) | banana 查询向量成为第一名 | [HTML](task2_banana.html) |
| [任务三](task3_score95.jpg) | score≥95 返回 apple、database | [HTML](task3_score95.html) |

生成方式：运行 02_run_all.py 后，以 03_export_evidence.py 导出证据页，再使用浏览器截图。每次实验使用独立数据库，不自动删除既有数据。报告采用其中一张核心图，其他图像作为实验附件保留。
