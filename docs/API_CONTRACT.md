# API 契约草案 v0

负责人在 M0 冻结 v1 前可以讨论调整；队友 B 可按本草案 mock，不能视作后端已实现。统一前缀 `/api`、JSON、UTF-8、ISO 8601 时间；ID 为整数。列表响应含 items/total/page/page_size，页大小上限建议 100。

| 方法与路径 | 权限 | 输入或结果 |
| --- | --- | --- |
| POST /auth/login | 公开 | username/password → 当前用户；服务端会话 |
| POST /auth/logout | 已登录 | 注销会话 |
| GET /auth/me | 已登录 | id/role/display_name |
| GET /books | 已登录 | q/category_id/author_id/available_only/page/page_size，返回公开书目 |
| GET /books/{id} | 已登录 | 详情，authors/category/summary/total_copies/available_copies |
| POST /books | ADMIN | title/isbn/category_id/author_ids/summary/total_copies |
| PATCH /books/{id} | ADMIN | 修改元数据；库存调整采用专门操作，不允许随意传 available |
| DELETE /books/{id} | ADMIN | 下架并发出检索删除任务，历史记录保留 |
| GET/POST /authors | GET 已登录；POST ADMIN | 列表/新增；修改删除接口由 v1 补全 |
| GET/POST /categories | GET 已登录；POST ADMIN | 列表/新增；修改删除接口由 v1 补全 |
| GET/POST /readers | ADMIN | 列表/创建读者和关联账号，返回不得含密码哈希 |
| PATCH /readers/{id} | ADMIN | eligible/enabled/max_loans/loan_days |
| GET /loans/mine | 已登录读者 | 当前用户自己的借阅；不能接受任意 reader_id 作为本人查询 |
| GET /loans | ADMIN | 可按 reader_id/state/overdue 筛选 |
| POST /loans | READER 或 ADMIN | book_id/request_id；ADMIN 可指定 reader_id，READER 由会话决定 |
| POST /loans/{id}/return | 所有人中的本人或 ADMIN | 仅 ACTIVE 可归还 |
| POST /loans/{id}/renew | 本人或 ADMIN | 不逾期，次数未超限 |
| POST /loans/{id}/resolve | ADMIN | outcome=LOST/DAMAGED、note，关闭借阅并维护库存 |
| POST /books/{id}/inventory-adjustments | ADMIN | delta/reason，不能使库存非法；实际方案由 v1 明确 |
| GET /stats/overview | ADMIN | 借阅总数、活动数、逾期数、分类/热门汇总 |
| POST /search/semantic | 已登录 | query/top_k/category_id/available_only，返回真实书目及距离 |

图书列表默认只显示 ACTIVE；管理员显式筛选可看下架数据。修改作者/类别的完整 CRUD、统计子接口、库存调整和新建账号的具体字段必须在 v1 补齐后再联调，避免扩大初始冻结范围。

## 成功与错误

成功用适当 2xx，返回对象或列表；错误用对应状态码，并统一结构：

```json
{"error":{"code":"OUT_OF_STOCK","message":"该图书暂无可借库存","request_id":"trace-id"}}
```

401 未登录，403 无操作权，404 不存在或对当前用户不可见，409 重复/业务冲突，422 输入非法，503 数据库或检索暂不可用。内部错误不回传 SQL、密码或栈。

业务 code 至少包括 OUT_OF_STOCK、DUPLICATE_LOAN、LOAN_LIMIT、OVERDUE_RESTRICTED、ALREADY_CLOSED、RENEW_LIMIT、INVALID_INPUT。网络失败时前端不得将操作标成成功。

会话优先同源 HttpOnly cookie；写操作配套 CSRF 校验/SameSite 策略，开发与部署配置分别说明；密码采用 Argon2/bcrypt 等成熟方案，不使用明文或 MD5。机制最终由负责人在 v1 固定，前端不自造登录状态。

## 检索与同步约束

- 仅索引公开书名、简介与主题；文档 id 映射 book_id，附 content_version。
- 新增/元数据修改/下架与同步任务在同一关系事务提交，向量写入由轻量任务消费者完成，支持重试和重建。
- 每次任务先读当前书目版本，拒绝旧任务覆盖新版本；软删除/下架即使向量删除失败也立即由 SQL 可见性检查屏蔽。
- 语义候选回 SQL 查询 ACTIVE、类别和实时库存，维持语义顺序；过滤不足时有界扩大候选集，达不到 Top-K 可少返回，不能补无效图书。
- 返回的 distance 是距离而非置信度；不声明固定阈值具有通用准确率。
- 搜索不负责库存承诺，真正借阅重新走事务。检索不可用时显示错误，普通 SQL 查询仍可用。
