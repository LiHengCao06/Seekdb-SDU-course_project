# A 组工作交接

基于 feat/backend-core 的 b0b6884。范围依据 [当前任务书](../../docs/tasks/MEMBER_A.md)。

## 负责人接入

- 将 backend.app.api.loans.router 和 backend.app.api.stats.router 注册到应用。
- 在负责人的 LoansPort 工厂中复用 backend.app.services.loan_queries.build(database, settings).list_mine。该查询对象只实现读侧方法。
- 管理页路径为 /assets/admin/loans/index.html，先通过核心页面登录管理员。
- GET /api/admin/loans?page=1&page_size=20&reader_id=1001&state=ACTIVE&overdue_only=true 返回 LoanPage 结构，额外提供 reader_name、operator_id、overdue、resolution_note。GET /api/admin/stats/loans?limit=10 返回 as_of、popular、categories、overdue。两者使用共享管理员依赖。
- 代借采用 POST /api/loans，归还采用 POST /api/loans/{id}/return。丢失/损坏按钮预留 POST /api/admin/loans/{id}/resolve，拟用 JSON {"state":"LOST","resolution_note":"核实遗失"}，损坏为 DAMAGED。此路径与载荷待负责人确认并实现。

## DDL 审核

- 用户、读者、会话与核心 auth.sql 一致。历史借阅和同步任务以外键保留书目关联。
- 请负责人确认 loans 的 active_marker 约束、幂等键作用域 UNIQUE(operator_id,request_id) 和终态字段。operator_id 为借出时的操作人，后续操作审计由事务模块确定，保持原始发起人可追溯。
- 请 B 确认 search_sync_jobs 的 book_id、target_version、operation、state、retry_count、last_error、created_at。同一书目版本只有一条任务，下架后先保留书目行供 DELETE 任务重试。

初始化、测试命令及预期结果见 [SQL 说明](../../sql/README.md) 与 [查询脚本](../../sql/003_queries.sql)。

## 验收记录

2026-12-16，WSL Ubuntu，Python 3.12.3，pylibseekdb 1.4.1.post2，SELECT VERSION() 返回 5.7.25-OceanBase seekdb-v1.4.1.0。关联 R01、R02、R05、R06、R11、E05。独立预览在空库运行 001 和 002，再由核心初始化身份。集成测试从核心身份表已存在的环境执行 001 和 002，两种顺序均成功。

在项目根目录使用 backend/requirements.lock.txt，运行 `python -m pytest tests/integration -q --tb=short`。全套 32 项通过，含 A 新增的 3 项集成测试。Starlette 对使用 httpx 的 TestClient 给出一条弃用提示。以下结果均来自临时真实库。

| 检查 | 预期 | 实测 |
| --- | --- | --- |
| 初始化 | 001 可重复，002 重复时报冲突并回滚 | 再次建表成功，重放种子被拒，3 本书可借量仍为 1、0、1 |
| 约束与历史 | 越界、重复、孤立引用均被拒绝，同书可有多条已归还记录 | CHECK 3819，唯一键 1062，外键 1451/1452，重复历史插入成功后回滚 |
| 关联查询 | 作者明细 4 行，借阅明细 3 行 | 多作者书目 301 占 2 行，借阅为 401、402、403 |
| 作者 CRUD | 新增、修改、查询、删除各 1 行 | 查询得到“演示作者（已修改）”，回滚后仍有 2 名作者 |
| 热门与分类 | 301 和 302 分别借出 2 次和 1 次，艺术类保留零值 | 热门 2、1 次，分类 2、1、0 次 |
| 逾期边界 | 2026-01-01 00:00 UTC 仅 401 逾期 | 402 恰好到期，未计入。执行计划为 TABLE RANGE SCAN，使用 idx_loans_state_due |
| 分页和权限 | 读者只见本人记录，全馆查询限管理员 | 1001 每页一条依次为 401、403。匿名请求 401，读者访问管理接口或指定其他读者返回 403，管理员筛选成功 |
| 浏览器 | 管理页显示 3 行，1001 + 已归还仅 1 行 | Chrome 验证返回借阅 403，仅逾期筛选得到 2 条，390 像素宽时页面无横向溢出 |

[全馆查询截图](../../docs/evidence/loans/overview.png) · [筛选截图](../../docs/evidence/loans/filtered.png)

管理页按运行时刻统计，因此两笔活动借阅都已逾期。固定 SQL 以 2026 年 1 月 1 日零时 UTC 为界，专门验证等于到期时刻的记录。截图通过 `python -m tests.db.preview` 加载真实核心会话与 A 的路由，预览期间写入服务未接入。待负责人确认接口、注册路由及组合 LoansPort 后，再联调代借、归还与异常处理。
