# 核心 API 契约 v1.0

本版本冻结负责人身份/读者接口与读者端桥接接口。机器契约见 [openapi.json](openapi.json)，类型定义见 backend/app/schemas.py，队友接入见 [INTEGRATION.md](INTEGRATION.md)。B 扩展图书写入与馆藏调整，A 扩展全馆查询和统计，负责人扩展丢失损坏处理；整合版已注册这些路由。完整清单以 OpenAPI 为准。

## 统一规则

- 前缀 /api，JSON、UTF-8；ID 为正整数，列表 page≥1、1≤page_size≤100。
- users.id = readers.user_id = ReaderView.id。角色为 ADMIN/READER；密码和哈希不返回。
- 所有写入模型拒绝未知字段。借阅数/天数/Top-K 等拒绝布尔冒充整数。
- 登录通过 library_session HttpOnly / SameSite=Strict cookie。客户端同源 credentials=same-origin，不用 localStorage 保存密码或会话。
- login 和 me 返回 csrf_token；除 login 外的受保护写请求发送 X-CSRF-Token。来源与 LIBRARY_PUBLIC_ORIGIN 一致，跨站拒绝；错误状态不会被页面当作成功。
- 成功响应为下列 DTO 或列表；错误统一 error 对象，含 code/message/request_id，响应头也提供 X-Request-ID。错误不回传输入密码、SQL 或栈。

## 实现的 HTTP 接口

| 方法与路径 | 权限 | 输入 | 成功 |
| --- | --- | --- | --- |
| GET /health | 公开 | 无 | 200 status/version；为应用存活检查 |
| GET /system | 公开 | 无 | 200 身份存储、catalog/loans/search 的 demo/connected/unavailable 标识 |
| POST /auth/login | 公开，来源检查 | username/password | 200 SessionView + cookie |
| GET /auth/me | 已登录 | cookie | 200 SessionView，刷新页面取回 csrf_token |
| POST /auth/logout | 已登录+CSRF | 无 | 204，删除服务端会话和 cookie |
| GET /readers | ADMIN | q/page/page_size | 200 ReaderPage |
| POST /readers | ADMIN+CSRF | ReaderCreate | 201 ReaderView |
| PATCH /readers/{id} | ADMIN+CSRF | ReaderPatch | 200 ReaderView；id 是 user_id |
| GET /books | 已登录 | q/category_id/author_id/available_only/page/page_size | 200 BookPage |
| GET /books/{id} | 已登录 | 书目 id | 200 BookView |
| GET /categories | 已登录 | 无 | 200 Label 数组 |
| GET /loans/mine | READER | page/page_size | 200 LoanPage；拒绝 reader_id 查询参数 |
| POST /loans | 已登录+CSRF | book_id/request_id/可选 reader_id | 201 LoanView；读者只能指定本人，管理员可代办 |
| POST /loans/{id}/return | 已登录+CSRF | 记录 id | 200 LoanView，服务需核对所有权 |
| POST /loans/{id}/renew | 已登录+CSRF | 记录 id | 200 LoanView，服务需核对所有权 |
| POST /admin/loans/{id}/resolve | ADMIN + CSRF | state 取 LOST 或 DAMAGED，resolution_note 1–500 字 | 200 LoanView，已结案返回 409 |
| POST /search/semantic | 已登录+CSRF | SearchInput | 200 SearchView；默认服务未接入时为 503 |

## DTO

- UserView：id、username、display_name、role、enabled。
- SessionView：user（UserView）、csrf_token。
- ReaderView：UserView + eligible、max_loans、loan_days。
- ReaderCreate：username（3–64 个 ASCII 字母/数字/_.-，统一小写）、password（8–128）、display_name（1–80）、eligible（默认 true）、max_loans（1–50，默认5）、loan_days（1–180，默认30）。
- ReaderPatch：display_name/eligible/enabled/max_loans/loan_days 的非空子集，拒绝空对象和显式 null；禁用账号立即撤销会话。
- Label：id、name。
- BookView：id、isbn（可空）、title、summary、category（Label）、authors（Label 数组）、total_copies、available_copies、status（ACTIVE/INACTIVE）。
- LoanView：id、reader_id、book（BookView）、state（ACTIVE/RETURNED/LOST/DAMAGED）、borrowed_at、due_at、closed_at（可空）、renew_count。日期须包含时区，SQL UTC 值由适配器转换。
- ReaderPage/BookPage/LoanPage：items、total、page、page_size。
- BorrowInput：book_id、request_id（8–64，ASCII 字母/数字/_/-）、reader_id（可选）。同一操作者重复 request_id 不重复扣减，不同内容复用 key 返回冲突。
- SearchInput：query（1–500）、top_k（1–20，默认5）、category_id（可选）、available_only（默认false）。SearchView 为 query、items；items 每项包含 book、distance（实际向量距离，不是置信度）。

## 错误

```json
{"error":{"code":"OUT_OF_STOCK","message":"这本书暂无可借库存","request_id":"generated-id"}}
```

401 AUTH_REQUIRED/INVALID_CREDENTIALS；403 FORBIDDEN/CSRF_REJECTED/ORIGIN_REJECTED/READER_REQUIRED；404 BOOK_NOT_FOUND/READER_NOT_FOUND/LOAN_NOT_FOUND；409 USERNAME_TAKEN、重复借阅/请求冲突/借阅超限/无库存/重复归还/续借超限等；422 INVALID_INPUT；429 LOGIN_RATE_LIMIT；503 MODULE_NOT_CONNECTED/DATABASE_UNAVAILABLE。

未知路径/不支持方法使用 HTTP_ERROR。账号不存在、密码错误和已禁用采用相同登录失败提示。不可见借阅返回 404，不泄露他人记录。

## 联调与真实业务边界

--demo 只为书目/借阅提供内存样例，身份和读者信息始终为真实 SeekDB SQL。样例支持页面错误/流程检查，但不构成关系表事务或并发验收。搜索服务缺失时不伪造数据。

通过 factory 接入真实服务后，路由、鉴权、DTO 和前端调用保持不变。只接入部分服务时，其他模块保持 503，不与不相关的样例 ID 混用。各实现负责事务内重读状态、所有权、真实库存及检索同步，并交付实际测试。新增管理员路由先 review，避免重复注册当前 URL。
