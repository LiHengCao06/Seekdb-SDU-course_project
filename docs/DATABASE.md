# 数据库设计与 SQL 实现

DDL、种子和查询见 [SQL 初始化说明](../sql/README.md)。与负责人及 B 的字段审核事项见 [交接](../communication/handoffs/member-a-database-loan-queries.md)。

身份表与核心框架的 [auth.sql](../backend/app/sql/auth.sql) 一致。业务表复用用户和读者主键。接口接入见 [INTEGRATION.md](INTEGRATION.md)。

## ER 与关系

```mermaid
erDiagram
  USERS ||--o| READERS : has
  USERS ||--o{ AUTH_SESSIONS : authenticates
  READERS ||--o{ LOANS : borrows
  USERS ||--o{ LOANS : operates
  CATEGORIES ||--o{ BOOKS : classifies
  BOOKS ||--o{ BOOK_AUTHORS : has
  AUTHORS ||--o{ BOOK_AUTHORS : writes
  BOOKS ||--o{ LOANS : loaned
  BOOKS ||--o| BOOK_VECTORS : indexes
  BOOKS ||--o{ SEARCH_SYNC_JOBS : synchronizes
```

| 表 | 关键字段 | 约束/说明 |
| --- | --- | --- |
| auth_sessions | token_hash PK, user_id FK, csrf_token, expires_at, created_at | 核心鉴权会话，按用户和到期时间索引 |
| users | id PK, username, password_hash, role, enabled, created_at | username UNIQUE；role 为 ADMIN/READER；只保存安全密码哈希 |
| readers | user_id PK/FK users, display_name, eligible, max_loans, loan_days | 正数额度/天数；作为读者并发操作锁定点 |
| categories | id PK, name | name UNIQUE |
| authors | id PK, name | 作者允许同名，不强加 name 唯一 |
| books | id PK, isbn, title, category_id FK, summary, total_copies, available_copies, status, content_version | isbn 可空，非空唯一；0≤available≤total；status ACTIVE/INACTIVE；版本单调递增 |
| book_authors | book_id FK, author_id FK, author_order | 联合 PK(book_id,author_id)，顺序值正数 |
| loans | id PK, reader_id FK, book_id FK, operator_id FK, borrowed_at, due_at, closed_at, state, renew_count, request_id, active_marker, resolution_note | ACTIVE/RETURNED/LOST/DAMAGED；非 ACTIVE 必须关闭；到期晚于借出；续借次数非负 |
| search_sync_jobs | id PK, book_id FK, target_version, operation, state, retry_count, last_error, created_at | UPSERT/DELETE；PENDING/RUNNING/DONE/FAILED；每书目版本唯一，支持失败重试 |

初版统一 users 角色，管理员代办 loan 时记录实际 operator_id，借阅所属人仍为 reader_id。多作者使用关联表，不在 author 字符串里存逗号列表。

活动借阅使用 UNIQUE(reader_id, book_id, active_marker)。ACTIVE 时 marker=1，关闭时为 NULL。实测同一读者、同一本书允许多条已关闭记录，再插入一条活动记录时唯一键拒绝重复。CHECK 显式检查 marker 非空，防止 NULL 绕过活动状态校验。

request_id 在操作人范围唯一，DDL 使用 UNIQUE(operator_id, request_id)。借出时保存发起人、目标读者及图书。负责人实现写入时须检查相同键的载荷，若读者或书目不一致则返回冲突。

## 生命周期和删除策略

- 一条 loans 表达一次借阅；续借更新到期与次数，不插入第二条借阅。
- ACTIVE → RETURNED/LOST/DAMAGED 为终态，终态不得再次归还或重复调整。
- 逾期由 ACTIVE 且 due_at < 当前时间判定，不另外维护容易失真的 OVERDUE 状态。
- 正常归还 available+1；丢失/损坏关闭借阅、total-1，available 不增加，保留说明；total 表示纳入流通的馆藏，损坏实体不计入可流通总数。
- 读者有逾期时禁止新借与续借；新借需 enabled、eligible、未超限；初始建议最多续借 1 次，具体期限由负责人确认。
- 有历史借阅的图书/读者禁止物理删除，改下架/禁用；无历史关联且无待处理同步任务时才能按受控流程删除。
- 删除图书之前先在同事务写 DELETE 同步任务，保留书目墓碑/软删除直至清理完成，避免外键导致删除任务丢失。物理清理属于后续维护，不作为普通删除按钮的直接行为。
- 禁止直接修改 available；库存调整需事务校验，新的 total 不能小于未归还数量。

## 借阅事务设计

1. 服务端鉴权和校验 ID/请求字段；开启独立连接上的事务。
2. 锁定目标 readers 行，再锁 books 行；各相关流程使用相同锁顺序。按已验证的隔离级别与读取方式，在读者锁之后读取当前活动借阅和逾期，避免旧快照计数。
3. 检查资格、额度、逾期、书目状态、重复活动借阅、请求幂等。
4. 执行带 `available_copies > 0` 条件的原子扣减；检查受影响行数为 1。
5. 写入借阅记录，提交。任一步失败回滚；完整性冲突转业务提示，不输出数据库栈。

只锁书目无法防止同一读者同时借不同书突破上限，因此需要读者锁。死锁/锁超时采用有限重试或可重试错误，不无限循环。

归还/续借/丢失损坏：先查借阅定位所属读者/图书，再按 readers → books → loans 锁定并重新校验状态；定位查询不是最终状态判断。重复归还返回冲突，库存不得增加两次。管理员代办遵守同样事务。

## 索引与验证

- users(username) UNIQUE：登录定位。
- books(isbn) UNIQUE；books(category_id,status)：分类/上下架查询。
- book_authors(author_id,book_id)：按作者找书及 JOIN。
- loans(reader_id,state,due_at)：本人活动记录、额度/逾期检查。
- loans(book_id,borrowed_at)：书目借阅记录与热门统计。
- loans(state,due_at)：全馆逾期列表。
- loans(borrowed_at,id)：管理页借阅时间倒序与同一时间的稳定分页。
- search_sync_jobs(state,created_at,id)：按状态扫描待处理任务。

在 SeekDB v1.4.1.0 的固定样例中，003 的逾期明细 EXPLAIN 为 TABLE RANGE SCAN，使用 idx_loans_state_due，估计一行。统计按借阅记录计数。续借只改变到期时间和续借次数。分类按书目当前分类汇总，包含零借阅分类。历史明细保留下架图书。多作者在分页后按 author_order 批量读取，同一本书的多个作者只占一个借阅名额。

## SQL 交付清单（A 负责 001–003，负责人负责 004）

| 文件 | 内容 |
| --- | --- |
| sql/001_schema.sql | 表、约束、索引，说明数据库与字符集；不默认删除已有库 |
| sql/002_seed.sql | 可复现种子数据与预期数量；避免重复执行污染，写清重置方式 |
| sql/003_queries.sql | 作者 CRUD、图书/作者/类别 JOIN、读者/图书/借阅 JOIN、热门/分类/逾期聚合及执行计划 |
| sql/004_transactions.sql | 负责人维护借还事务与并发验证 |

实测结果与负责人待接入事项见 [A 组交接](../communication/handoffs/member-a-database-loan-queries.md)。

### 检索表

[检索适配器](../backend/app/search/adapter.py)启动时创建 book_vectors(book_id 主键, content_version, embedding VECTOR(512))。book_id 与 books.id 逻辑关联，无物理外键。图书内容变化时写入同步任务，检索只关联版本一致且上架的书目，库存直接读 books。向量更新期间该书可能暂时搜不到。
