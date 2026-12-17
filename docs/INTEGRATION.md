> 当前整合版见[运行及接口说明](../communication/handoffs/integrated-library.md)。下文记录原始分工约定。现在通过 Search.apply_change 向 SyncWorker 注入实例方法，服务内自动消费任务。

# 队友接入手册：核心接口 v1

基线分支 feat/backend-core。先同步此分支的框架与 DTO，再开发自己的服务；不需要修改读者页面的 URL 或字段。最终通过 PR 汇入 develop。

## 已实现与联调范围

- users/readers/auth_sessions 为真实 SeekDB SQL 表；密码 Argon2id 哈希，服务端会话、退出撤销、管理员权限与 CSRF 均已实现。
- --demo 显式开启时，书目与借阅使用内存样例，页面显示联调标识；重启会重置。这些行为用于验证页面调用，不作为 真实关系表事务或并发验收结果。
- 语义检索默认返回 503 MODULE_NOT_CONNECTED，不使用关键词搜索伪造语义距离。
- 不提供 factory、也不显式选择 demo 时，业务端口返回 503，不静默填充假数据。

## 三个服务端口

Python 类型约定见 backend/app/integrations/contracts.py，DTO 见 backend/app/schemas.py；HTTP 约定见 docs/API_CONTRACT.md，机器可读版本为 docs/openapi.json。

工厂是 `模块路径:函数名`，函数签名为 `build(database, settings)`，返回下列服务之一。可通过 .env 设置：

```dotenv
LIBRARY_INTEGRATION_MODE=plugins
LIBRARY_CATALOG_FACTORY=backend.app.services.catalog_adapter:build
LIBRARY_LOANS_FACTORY=backend.app.services.loan_adapter:build
LIBRARY_SEARCH_FACTORY=backend.app.search.adapter:build
```

路径指向各成员实际交付的模块，不能直接照抄不存在的类。工厂仅在启动时调用一次，返回的服务可提供可选 close() 清理模型/客户端；每次 SQL 操作仍须独立获取连接。

只配置一部分 factory 时，其余端口保持 503，不与独立样例数据混用。这样真实书目的 ID 不会意外进入无关的演示借阅库存。

### B 负责 CatalogPort，负责人负责 SearchPort

CatalogPort：

```python
list_books(*, q, category_id, author_id, available_only, page, page_size)
get_book(book_id)
categories()
```

返回 BookPage、BookView、Label 列表（或相同字段的 dict）。只返回 ACTIVE 书目，库存读取业务 SQL；作者用数组、类别用 id/name 对象，不改成字符串。找不到书目抛 ApiError(404, "BOOK_NOT_FOUND", "图书不存在或已下架")。

SearchPort：`query(actor, payload)`，payload 是 SearchInput；返回 `{"query": "...", "items": [{"book": BookView, "distance": 0.23}]}`。距离来自实际 SeekDB，候选回 SQL 核验有效性与实时库存。无需改 frontend/reader/app.js。

图书写入、作者/类别维护、同步状态的管理员接口可新增 router，再由负责人在 main.py 注册；不要重复注册现有 GET /api/books、GET /api/books/{id}、GET /api/categories、POST /api/search/semantic。需要改变 DTO 时先更新契约并 review。

B 的 workers 调用负责人计划提供的 backend.app.search.indexer.apply_change(book_id, content_version, operation)。操作取 UPSERT 或 DELETE，成功或过期跳过时正常返回，异常由 B 记录并重试。负责人核对 SQL 当前版本，防止旧任务覆盖新版。联调前可用测试替身。

### 负责人组装 LoansPort 并负责全部借阅写入

A 在 backend/app/services/loan_queries.py 提供 build(database, settings)，返回实现下方 list_mine 的查询对象。A 另提供全馆查询与统计路由。负责人实现借还续借及管理员丢失损坏接口，A 的管理页面调用这些接口。

LoansPort：

```python
list_mine(reader_id, *, page, page_size)
borrow(actor, reader, book_id, request_id)
return_book(actor, loan_id)
renew(actor, loan_id)
```

actor、reader 均由服务端生成；reader.id 就是 readers.user_id。borrow 收到的 reader 是请求时快照，必须在 SQL 事务锁定相应行后重读资格、禁用状态、额度和活动借阅，不能把快照当作并发下的最终状态。

return_book/renew 必须检查 loan.reader_id == actor.id 或 actor.role == ADMIN；不可见记录统一 404，不泄露他人借阅。写入操作包括库存/记录同事务、幂等、重复归还、逾期/续借限制；错误抛 ApiError，不能返回 HTTP 200 加 success=false。

借阅 DTO 包含 book 对象，日期统一携带 UTC 时区；保留原 book_id 在内部 SQL 中，不能用前端传入 book 对象作为事实来源。

A 可为管理员借阅查询、统计新增 router；不要重复注册现有读者借阅桥接路由。所有新增写接口需 Depends(require_csrf)，管理员接口需 Depends(require_admin)。

## 共享鉴权和 SQL 工厂

```python
from fastapi import Depends
from backend.app.security.dependencies import current_user, require_admin, require_reader, require_csrf
from backend.app.core.errors import ApiError

# 路由依赖可写 user=Depends(current_user)。不要在模块全局保存当前用户。
# 工厂收到的 database 与 request.app.state.database 是同一生命周期对象。
with database.transaction() as connection:
    with connection.cursor() as cursor:
        cursor.execute("UPDATE ... SET ... WHERE id=%s", (record_id,))
# 正常退出自动提交；异常回滚；每次连接用完关闭。只读用 database.connection()。
```

SQL 参数用占位符；不得全局共享 cursor/连接。默认返回 DictCursor，时区为 UTC；先完成所有连接的关闭，再结束数据库生命周期。

auth.sql 定义本版 users/readers/auth_sessions。A 的 001_schema.sql 应与这三张表保持兼容，不重命名用户字段、不用明文密码、不删除现有账号。新增业务表和索引由 A 管理；字段迁移先 review，再写迁移说明，不能靠 CREATE TABLE IF NOT EXISTS 掩盖不兼容结构。

## 联调验收

1. 使用锁定依赖，初始化真实账号，明确选择 demo 或 plugins。
2. 运行 `python -m pytest tests/integration -q`；身份/权限测试在真实 SeekDB SQL 上执行。
3. 模块接入后运行同样的读者流程，再补自己的 SQL 事务、并发、检索与同步用例。
4. 浏览器检查登录、筛选、详情、借阅、续借、归还、错误提示；管理员检查读者维护；关闭浏览器缓存后复测。
5. 提交 factory 模块路径、运行步骤、DDL/迁移、实际结果和脱敏截图到 communication/handoffs。不能将内存样例通过等同于生产模块通过。
