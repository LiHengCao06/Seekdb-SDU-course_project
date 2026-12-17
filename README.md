# 学院智能图书借阅管理系统

数据库系统综合应用实验：先完成关系数据库与借阅业务，再接入 SeekDB 中文语义检索（实验 0 + 实验 3）。

整合版已接入 A 的关系表、借阅查询和统计，以及 B 的书目管理和同步任务。借还、续借、丢失损坏和语义找书使用同一个 SeekDB 实例。详见[整合交接](communication/handoffs/integrated-library.md)。

## 启动整合版

在 Ubuntu 仓库根目录使用[核心环境](docs/CORE_RUNBOOK.md)，并按[实验 3](labs/lab3/README.md)准备独立环境和本地 BGE 模型。已有账号和书目可跳过两条初始化命令。

```bash
source ~/seekdb-labs/library-core/.venv/bin/activate
python -m backend.app.manage init-demo
python -m backend.app.services.catalog_demo
python -m backend.app.library serve
```

打开 http://127.0.0.1:8766/ 。管理员侧栏可进入图书管理和借阅统计。六本种子书用于功能演示，部分作者及书目信息为模拟数据。借阅会实际修改数据库。服务自带同步线程，同一嵌入式目录只启动一个进程。

## 队友 A 的交付内容

开发分支为 `feat/database-sql`，PR 目标为 `develop`。本模块基于 `feat/backend-core` 的 `b0b6884`，复用核心连接工厂、会话和管理员鉴权。[任务书](docs/tasks/MEMBER_A.md) · [交接与实测记录](communication/handoffs/member-a-database-loan-queries.md)

| 已完成任务 | 实现及验收结果 |
| --- | --- |
| 数据库设计 | [ER 图与数据字典](docs/DATABASE.md) 覆盖 9 张表，包含身份、书目、借阅和检索同步任务。实测主外键、唯一性、库存上下限和历史关联约束。 |
| 建表与种子 | [001 建表](sql/001_schema.sql) 可重复执行。[002 种子](sql/002_seed.sql) 提供 2 名样例读者、3 个分类、2 名作者、3 种图书和 3 条借阅。重复写入会触发唯一键冲突并回滚。 |
| SQL 验证 | [003 查询](sql/003_queries.sql) 包含作者 CRUD、2 条业务 JOIN、3 条统计查询和 EXPLAIN。实测逾期明细使用 `idx_loans_state_due` 范围扫描。 |
| 借阅查询与权限 | [本人借阅](backend/app/services/loan_queries.py) 按登录读者分页，支持多作者和历史记录。[管理员查询](backend/app/api/loans.py) 支持读者编号、状态和逾期筛选。普通读者直接访问管理接口返回 HTTP 403。 |
| 管理页与统计 | [管理页面](frontend/admin/loans/index.html) 展示借阅明细及[全馆统计](backend/app/services/stats.py)，包括热门图书、分类借阅量和逾期读者。已验证组合筛选、空结果和移动端宽度。 |

### 运行 A 的独立预览

在 Linux 或 WSL 的仓库根目录使用 Python 3.12。首次运行时创建虚拟环境并安装锁定依赖。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.lock.txt
python -m tests.db.preview
```

1. 打开[登录页](http://127.0.0.1:8767/)，使用账号 `preview` 和本机 `runtime/loan-preview.json` 中本次生成的密码。
2. 登录后在同一浏览器打开[借阅管理页](http://127.0.0.1:8767/assets/admin/loans/index.html)。首页默认进入馆藏列表，独立预览中会提示“图书服务尚未接入”。借阅查询和统计可直接使用。
3. 输入读者编号 `1001`，选择“已归还”并查询。列表应只显示借阅编号 `403`，下方统计仍覆盖全馆。
4. 按 Ctrl+C 退出预览，临时数据库和本次登录凭据会随之清理。持久库初始化步骤见 [SQL 运行说明](sql/README.md)。

[全馆借阅与统计截图](docs/evidence/loans/overview.png) · [组合筛选截图](docs/evidence/loans/filtered.png)

### 复现验证

在已激活的虚拟环境中运行以下命令。测试会创建独立临时数据库。

```bash
python -m pytest tests/integration/test_loan_queries.py -q -s
python -m pytest tests/integration -q --tb=short
```

实测环境为 SeekDB v1.4.1.0 和 pylibseekdb 1.4.1.post2。全套 32 项集成测试通过，其中 A 新增 3 项。固定统计时刻为 2026 年 1 月 1 日 00:00 UTC，借阅 401 已逾期，402 恰好到期。管理页以当前时间计算逾期，因此结果会随时间变化。

### 团队联调

- 负责人审核表结构，注册 `backend.app.api.loans.router` 和 `backend.app.api.stats.router`，将 `list_mine` 接入 `LoansPort`。管理页提供代借、归还、丢失和损坏入口，独立预览中写操作禁用。丢失和损坏接口路径与载荷待负责人确认。
- 队友 B 核对 `search_sync_jobs` 的书目编号、目标版本和操作类型。借阅写事务、`004_transactions.sql` 与并发测试归负责人维护。

## 功能范围

- 管理员：维护图书、作者、类别、读者，办理借还、续借、丢失及损坏登记，查询统计。
- 读者：查询图书、管理自己的借阅、自然语言找书；不能查看其他读者的借阅。
- 重点：CRUD、JOIN、聚合、主外键与索引、借还事务、并发争借、服务端权限、检索同步。
- 暂不做：多馆调拨、真实支付、预约排队、复杂罚款结算、独立聊天机器人。

## 文档导航

| 文档 | 用途 |
| --- | --- |
| [项目路线](docs/PROJECT_PLAN.md) | 架构、阶段与集成顺序 |
| [要求与验收](docs/REQUIREMENTS.md) | 必做项与团队增强项 |
| [三人分工与任务书](docs/tasks/README.md) | 后续三人等量工作包、交付物与完成指标 |
| [数据库设计](docs/DATABASE.md) | ER、关系表、事务与 SQL 清单 |
| [接口 v1](docs/API_CONTRACT.md) | 已实现的请求/响应与错误结构 |
| [运行说明](docs/CORE_RUNBOOK.md) | 初始化、启动、账号和测试 |
| [队友接入手册](docs/INTEGRATION.md) | A/B 的 factory 适配与 SQL/鉴权边界 |
| [Git 协作规范](CONTRIBUTING.md) | pull、push、PR 与分支 |
| [交流区](communication/README.md) | idea、review、决策与交接 |
| [阶段性报告提纲](docs/reports/MIDTERM_OUTLINE.md) | 按老师模板组织真实进展 |
| [实验 0](labs/lab0/README.md) | 基础脚本、真实结果与复现方法 |
| [本机环境及清理](docs/LOCAL_ENVIRONMENT.md) | D 盘路径、安装清单与卸载顺序 |

## 目录

```text
backend/           Python 服务端：鉴权、业务、数据库和检索适配
frontend/          HTML/CSS/JavaScript 页面
sql/               建表、种子数据、查询和事务示例
tests/             数据库、权限、事务和并发验证
labs/              实验 0 / 3 脚本与真实结果
docs/              架构、契约、验收与报告
communication/     Git 管理的交流区
```

已验证 Python 3.12 + FastAPI + PyMySQL + SeekDB SQL；锁定依赖见 backend/requirements.lock.txt。在仓库根目录执行 `python -m backend.app.manage init-demo`，然后 `python -m backend.app.manage serve --demo`，访问 http://127.0.0.1:8766 。完整步骤与真实/样例边界见运行说明。

## 首次协作

```bash
git clone https://github.com/LiHengCao06/Seekdb-SDU-course_project.git
cd Seekdb-SDU-course_project
git fetch origin
git switch -c feat/your-task origin/develop
```

成员先阅读分工与契约，在自己的分支开发，经 PR 合入 `develop`，负责人集成到 `main`。当前分支规范是团队约定，未配置 GitHub 强制保护。
