# 学院智能图书借阅管理系统

数据库系统综合应用实验：先完成关系数据库与借阅业务，再接入 SeekDB 中文语义检索（实验 0 + 实验 3）。

**当前版本：实验 0 已完成；核心框架、SeekDB SQL 登录/会话/读者管理、读者页面和 v1 接口已实现。图书/借阅可显式启用联调样例，真实业务与语义检索通过适配端口接入。**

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
| [数据库草案](docs/DATABASE.md) | ER、关系表、事务与 SQL 清单 |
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
