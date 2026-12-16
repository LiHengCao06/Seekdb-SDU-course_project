# 队友 B · 图书目录与检索同步交接

- 类型：handoff
- 作者：队友 B
- 日期：2026-12-16
- 状态：待负责人审核（未提交、未推送；本地工作区改动）
- 分支：`feat/semantic-search`，基于 `feat/backend-core` 的 `b0b6884`

## 本次交付

| 范围 | 文件 |
| --- | --- |
| CatalogPort 与目录服务 | `backend/app/repositories/catalog.py`、`backend/app/services/catalog.py`、`backend/app/services/catalog_adapter.py` |
| 建表依据（与 A 的 001_schema 字段一致） | `backend/app/sql/catalog.sql`（categories、authors、books、book_authors、search_sync_jobs） |
| 管理员路由 | `backend/app/api/books.py`（书目/作者/类别维护、馆藏调整、同步任务） |
| 同步 worker | `backend/app/workers/sync_worker.py` |
| 演示书目 | `backend/app/services/catalog_demo.py`（含简介，幂等） |
| 管理页面 | `frontend/admin/catalog/index.html`、`app.js`、`catalog.css` |
| 测试 | `tests/integration/catalog_fixture.py`、`test_catalog.py`、`test_sync.py` |

未改动负责人文件（`main.py`、`schemas.py`、`portal.py` 等均保持原样）。

## 接入方式

```dotenv
LIBRARY_INTEGRATION_MODE=plugins
LIBRARY_CATALOG_FACTORY=backend.app.services.catalog_adapter:build
```

负责人需在 `backend/app/main.py` 注册新增路由（本分支未改）：

```python
from .api import books
app.include_router(books.router)
```

现有 `GET /api/books`、`GET /api/books/{id}`、`GET /api/categories`、`POST /api/search/semantic` 不重复注册，接入 factory 后由真实目录服务生效。

## 新增 HTTP 接口（`/api` 前缀，除 GET /authors 外均须 ADMIN；写操作须 CSRF）

| 方法与路径 | 权限 | 说明 |
| --- | --- | --- |
| GET /admin/books | ADMIN | 管理员书目列表：q/category_id/author_id/status(ACTIVE/INACTIVE)/page/page_size |
| POST /books | ADMIN+CSRF | 新增图书（title、isbn 可空、category_id、author_ids、summary、total_copies）；写 `UPSERT` 任务 |
| PATCH /books/{id} | ADMIN+CSRF | 修改元数据（不接受 available/total）；仅索引字段变化时 `content_version+1` 并写 `UPSERT` |
| DELETE /books/{id} | ADMIN+CSRF | 下架（软删除）：`status=INACTIVE`、`content_version+1`，写 `DELETE` 任务 |
| POST /books/{id}/inventory-adjustments | ADMIN+CSRF | `{delta, reason}`：锁定书目后调整 total/available，不得小于未归还数量 |
| GET /authors | 已登录 | 作者列表（`q` 可选） |
| POST /authors、PATCH /authors/{id}、DELETE /authors/{id} | ADMIN+CSRF | 作者维护；改名会为关联在架图书写 `UPSERT` 任务；有关联时删除返回 409 |
| POST /categories、PATCH /categories/{id}、DELETE /categories/{id} | ADMIN+CSRF | 类别维护；改名会为类别下在架图书写 `UPSERT`；有书目时删除返回 409 |
| GET /admin/sync-jobs | ADMIN | 同步任务列表：state/book_id/page/page_size |
| GET /admin/sync/status | ADMIN | 各状态计数（PENDING/RUNNING/DONE/FAILED） |
| POST /admin/sync-jobs/{id}/retry | ADMIN+CSRF | 仅 FAILED 任务可重置为 PENDING（retry_count=0） |
| POST /admin/sync/rebuild | ADMIN+CSRF | 全量重建：在架书目登记 `UPSERT`、下架书目登记 `DELETE`（按当前 content_version 去重） |

### 关键业务规则

- 新增/修改/下架与 `search_sync_jobs` 写入**同一事务**；书目行 `FOR UPDATE` 锁定后再递增 `content_version`。
- 写操作校验：ISBN-10/13 格式与校验位、唯一性（409 `ISBN_TAKEN`）、类别/作者存在性、作者不可重复、至少一位作者、书名/简介非空、馆藏为正且不超过 100000。
- 读者调用任何写接口或 `/api/admin/*` 返回 403；未登录 401；缺 CSRF 403 `CSRF_REJECTED`。
- 馆藏调整只走 `/inventory-adjustments`；`available = total − 当前 ACTIVE 借阅数`，`new_total < 未归还数` 返回 409 `INVENTORY_CONFLICT`。`reason` 仅写入应用日志（未新增表，避免改 A 的 schema）。
- 新增错误码：`ISBN_TAKEN`、`BOOK_INACTIVE`、`BOOK_ALREADY_INACTIVE`、`BOOK_CONFLICT`、`INVENTORY_CONFLICT`、`CATEGORY_EXISTS`、`CATEGORY_IN_USE`、`CATEGORY_NOT_FOUND`、`AUTHOR_NOT_FOUND`、`AUTHOR_IN_USE`、`SYNC_JOB_NOT_FOUND`、`SYNC_JOB_NOT_FAILED`（409/404，与契约 `error` 结构一致）。

## 同步 worker

调用负责人约定的 `backend.app.search.indexer.apply_change(book_id, content_version, operation)`（`operation` 为 `UPSERT`/`DELETE`）。

```bash
# 处理当前待同步任务
python -m backend.app.workers.sync_worker --once
# 全量重建后处理
python -m backend.app.workers.sync_worker --rebuild --once
# 持续循环消费（有失败重试时等待 1 秒）
python -m backend.app.workers.sync_worker --watch
```

行为：

- 认领 `PENDING → RUNNING`；若任务 `target_version != books.content_version` 直接置 `DONE` 并跳过（旧任务不能覆盖新版或复活已下架书目）。
- 调用失败：`retry_count+1`，未达 `--max-retries`（默认 3）回到 `PENDING` 并记录 `last_error`；达到上限置 `FAILED`。
- 负责人 indexer 尚未交付时，任务会以 `ModuleNotFoundError` 记录并按重试策略置 `FAILED`，不会阻塞 admin 接口与页面。

## 演示数据

```bash
python -m backend.app.services.catalog_demo
```

幂等写入 3 个类别（计算机/文学/艺术）、4 位作者（顾青/许文/刘慈欣/费孝通）、6 本含简介的书目；其中《数据库入门》(ISBN 9787300000008)、类别与作者名与 A 的 `sql/002_seed.sql` 对齐，重复执行不新增；通过 CatalogService 写入，自动生成 6 条 `UPSERT` 同步任务。

## 测试结果（本机实测，2026-12-16）

环境：WSL Ubuntu（Python 3.14）与项目 `backend/requirements.lock.txt` 锁定依赖、嵌入式 SeekDB。

```bash
python -m pytest tests/integration -q
# 41 passed in 42.29s
```

其中 B 新增 12 项测试：`test_catalog.py`（7）覆盖 CatalogPort 过滤/详情/权限/CSRF、管理员 CRUD 与同步任务、ISBN/非法输入、馆藏调整（含未归还约束）、作者/类别维护、演示 seed 幂等；`test_sync.py`（5）覆盖 UPSERT/DELETE 应用、旧版本跳过、失败重试→FAILED→人工重试、缺失 indexer 记录失败、重建与同步管理接口。

CLI 冒烟：`catalog_demo` 创建 6 本书 → `sync_worker --once --max-retries 1` 输出 `processed 6 / failed_final 6`（缺 indexer 的预期结果）→ `--rebuild --once` 输出 `enqueued 6 / active 6 / inactive 0`。静态资源冒烟：`/assets/admin/catalog/index.html|app.js|catalog.css` 均 200；plugins 模式下 `/api/system` 的 catalog 为 `connected`。

## 接口例子

```http
POST /api/books
X-CSRF-Token: <csrf_token>
{"title":"数据库入门","isbn":"9787300000008","category_id":1,"author_ids":[1,2],"summary":"关系模型与事务","total_copies":2}

201 {"id":1,"isbn":"9787300000008","title":"数据库入门","category":{"id":1,"name":"计算机"},
     "authors":[{"id":1,"name":"顾青"},{"id":2,"name":"许文"}],
     "total_copies":2,"available_copies":2,"status":"ACTIVE"}
# 同一事务写入 search_sync_jobs(book_id=1, target_version=1, operation='UPSERT', state='PENDING')
```

```http
DELETE /api/books/1      → 200 {"id":1,...,"status":"INACTIVE"}
# 同事务 content_version+1 并写入 UPSERT/DELETE 任务：DELETE(book_id=1, target_version=2, operation='DELETE')

POST /api/books/1/inventory-adjustments   {"delta":-1,"reason":"破损下架"}
→ 200 total_copies/available_copies 按 total − ACTIVE 借阅数 更新，不得小于未归还数量

GET /api/admin/sync/status
→ {"counts":{"PENDING":1,"RUNNING":0,"DONE":0,"FAILED":0},"total":1}

POST /api/admin/sync/rebuild
→ {"enqueued":6,"active":6,"inactive":0}
```

## 固定演示查询与验证案例（供联调/答辩）

- 语义/类别/可借筛选（依赖负责人 SearchPort 接入）：`query="推荐有关人工智能与未来社会的科幻小说", top_k=5, available_only=true`；`category_id=文学, available_only=true`。
- 新增 → 同步 → 可查：管理员新增《人工智能：现代方法》→ `UPSERT(version=1)` → worker 调用 `apply_change` → 读者 `GET /api/books?q=人工智能` 命中，`GET /api/books/{id}` 返回 authors/category/实时库存。
- 修改简介 → 新版：`PATCH /api/books/{id} {"summary": ...}` → `content_version+1` 且新 `UPSERT` 任务；旧版本的待处理任务会被 worker 跳过（stale）。
- 下架 → 不可见：`DELETE` → `INACTIVE` 且 `DELETE(v+1)`；读者 `GET /api/books/{id}` 为 404、列表不含该书；即使 indexer 的 DELETE 失败置 FAILED，SQL 可见性仍屏蔽（测试 `test_inactive_book_hidden_even_if_delete_index_fails` 覆盖）。
- 映射说明：向量文档 id 即 `books.id`（SearchPort 侧），内容版本为 `books.content_version`；SearchPort 候选需回 SQL 校验 ACTIVE 与实时库存，详情走本模块 `get_book`（`GET /api/books/{id}`）。

## 待负责人/A 确认与联调

1. 负责人：在 `main.py` 注册 `books.router`；交付真实 `backend.app.search.indexer.apply_change` 后执行 `sync_worker --once` 做真实检索联调。
2. A：`sql/001_schema.sql` 与 `backend/app/sql/catalog.sql` 的 5 张表保持一致（已按 A 分支逐字对齐）；馆藏调整查询 `loans(state='ACTIVE')` 依赖 A 的 loans 表。
3. DTO：未改 `schemas.py`；新增管理员输入/同步任务 DTO 定义在 `backend/app/api/books.py`，如需并入 `docs/openapi.json` 请负责人确认后生成。
4. 浏览器人工验收（管理页交互、错误提示）尚未做，建议负责人在接入路由后走一遍固定演示查询。
