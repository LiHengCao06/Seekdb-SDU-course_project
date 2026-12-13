# 队友 A 任务指导书

姓名：________

工作包：数据库设计、SQL、借阅查询、统计与管理页。使用 feat/database-sql，PR 目标 develop。

## 交付物与步骤

1. **ER/SQL/种子。**维护 docs/DATABASE.md；提交 sql/001_schema.sql、002_seed.sql、003_queries.sql。至少包含 users、readers、books、authors、categories、book_authors、loans 和同步任务表，实际验证主外键、唯一性、数量约束和索引。
2. **借阅查询。**实现 list_mine(reader_id, *, page, page_size) 返回 LoanPage，按当前读者过滤。提供管理员全馆查询，支持按状态和读者筛选。
3. **统计与管理页。**提供借阅明细 JOIN、热门图书、分类借阅与逾期统计；实现管理员借阅列表/筛选和处理入口，可复用负责人 shared 样式及请求工具。
4. **查询验证。**用固定数据核对分页、逾期边界、热门排序和权限。管理员代办、丢失和损坏按钮调用负责人的写接口。

## 文件与接口边界

- sql/001–003、backend/app/api/loans.py、api/stats.py、services/loan_queries.py、services/stats.py、repositories/loans.py。
- tests/db/、tests/integration/test_loan_queries*、frontend/admin/loans/。
- 鉴权调用负责人提供的依赖，不另写一套会话；图书维护调用 B 的接口，不直接改 B 的路由。
- 负责人将你的查询接入 LoansPort，负责全部借阅写入、004_transactions.sql 和并发测试。先交付 DDL 与种子，再交查询和管理页。
- 有历史记录的书目/读者保留关联；SQL 初始化不默认删除已有非测试库。
- 同步任务表字段与 B 确认，book_id、版本和操作类型支持可靠重试。

## 完成指标

- 全新目标库按序建表/初始化成功，重复初始化行为有说明；每张表有用途和约束解释。
- 至少 2 条业务 JOIN、3 条聚合与对应预期结果；索引说明与实际查询一致。
- 普通读者只能查本人借阅，管理员可按条件查询；越权直接请求也被拒绝。

## PR 交接

附 ER/字典、SQL 顺序、真实数据库版本、初始化和测试命令、预期/实际结果、业务规则说明及截图。DDL/字段先由负责人审核，B 核对检索关联字段。

## 当前接入基线

先同步 feat/backend-core 的核心版本，遵循 [接入手册](../INTEGRATION.md) 和 [API v1](../API_CONTRACT.md)。身份表、共享鉴权和读者桥接路由已提供，提交查询函数路径和管理路由，由负责人统一注册。
