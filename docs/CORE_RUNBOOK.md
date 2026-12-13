# 核心版本运行说明

运行位置：D 盘 Ubuntu 24.04 WSL；Python 3.12。不要把数据库、模型或虚拟环境放 C 盘。实验 0 的 .venv 保持独立，本版本另建 library-core 环境。

## 首次启动

在 Ubuntu 中进入仓库根目录（含 backend/、frontend/）：

```bash
python3 -m venv ~/seekdb-labs/library-core/.venv
source ~/seekdb-labs/library-core/.venv/bin/activate
python -m pip install -r backend/requirements.lock.txt
# 如需自定义配置，把 .env.example 复制为 .env；已有 .env 不要覆盖。
python -m backend.app.manage init-demo
python -m backend.app.manage serve --demo
```

打开 http://127.0.0.1:8766 。使用本地 runtime/local-demo-accounts.json 中的 admin、reader1 或 reader2 随机密码；该文件不进入 Git，也不通过 HTTP 提供。没有默认公开密码，重复 init-demo 不修改已有账号密码。遗失凭据时先备份数据，再为独立新测试库初始化，不直接覆盖旧账号。

--demo 是明确的联调选择：身份和读者信息保存在 SQL，书目/借阅样例在内存中，语义服务为 503。若需按 .env 的插件配置运行，使用 `python -m backend.app.manage serve`，不加 --demo。接入步骤见 INTEGRATION.md。

## 本版页面与操作

- 读者：登录/退出、馆藏关键词与类别筛选、仅看可借、详情、借书、本人记录、续借与归还、语义找书入口。
- 管理员：登录/退出、读者查询/创建、编辑名称与额度/期限、借阅资格和账号启停。管理员不自动拥有“本人借阅”，需使用读者账号演示。
- 业务错误、无结果、网络失败、未接入服务均有提示；密码不保存在前端存储。

## 数据与生命周期

- 默认数据目录是 WSL 内 ~/seekdb-labs/library-core/database；该发行版 VHDX 位于 D 盘。LIBRARY_DATA_DIR 可指向另一独立 Linux 目录，不能复用实验 0 数据目录。
- users/readers/auth_sessions 为 SQL 持久化表；会话在重启后继续按到期时间校验。禁用账号同时撤销其会话。
- 应用自动幂等创建身份表，不删除或重置数据；不执行 A 的业务 SQL。全业务库的初始化顺序由 A 完成后集成。
- 一个进程管理一个 embedded 实例；不要为同一数据目录启动多个服务，不使用 --reload 或多 workers。改动后 Ctrl+C 正常停止，再重启；静态文件修改后刷新浏览器。
- 仅监听 127.0.0.1:8766，不对局域网或公网发布。HTTP 本地开发 cookie 不设 Secure；HTTPS 配置必须设 LIBRARY_COOKIE_SECURE=true。
- Session 使用 HttpOnly / SameSite=Strict cookie；受保护写操作需 X-CSRF-Token，来源校验使用 LIBRARY_PUBLIC_ORIGIN。浏览器地址要与该值一致，默认使用 127.0.0.1，不混用 localhost。
- 原始测试 XML、账号文件和本机路径只保存在 runtime。清理以 docs/LOCAL_ENVIRONMENT.md 与本机 inventory 为准。

## 检查与接口

```bash
python -m pytest tests/integration -q --junitxml=runtime/core-tests.xml
python -m pip check
python -m backend.app.manage export-openapi
```

`/docs` 为在线 Swagger，docs/openapi.json 为可提交的机器契约；API_CONTRACT.md 定义字段和错误。Cookie 会话可通过 login 获取；Swagger 的写操作填写 X-CSRF-Token，值来自 login 或 me 响应。

本版选择同源页面和 API，不开启跨域白名单。队友端口通过 factory 注入，不用前端改地址，也不引入独立登录体系。登录失败节流为单进程的教学部署策略；公开多实例部署需要另行评审。

## 开发文件归属

负责人维护 core、security、identity repository、auth/readers API 和 frontend/reader、frontend/shared。负责人提供 loans/search 适配，A 提供业务表、借阅查询与统计，B 提供 catalog 和同步任务。两人分别负责对应管理页。读者桥接路由在 api/portal.py，变更先 review，避免重复路由。

实际使用接口依据官方文档并在锁定版本上验证：

- https://github.com/oceanbase/seekdb-bindings/blob/main/python/README.md
- https://fastapi.tiangolo.com/tutorial/testing/
- https://argon2-cffi.readthedocs.io/en/stable/howto.html
