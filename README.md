# 学院智能图书借阅管理系统

数据库系统综合应用实验：先完成关系数据库与借阅业务，再接入 SeekDB 中文语义检索（实验 0 + 实验 3）。

**阶段成果：实验 0 基础操作与三个任务已运行通过，实测输出、五张截图和复现方法已留存。后续按三人任务指导书推进智能图书馆。**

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
| [接口草案](docs/API_CONTRACT.md) | 联调依据；变更须负责人审核 |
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

暂定 Python 3.12 + FastAPI + PyMySQL；业务表优先使用 SeekDB SQL，语义检索通过适配层接入。版本、依赖和启动命令经 M0 验证后固定，当前不提供未经验证的启动命令。

## 首次协作

```bash
git clone https://github.com/LiHengCao06/Seekdb-SDU-course_project.git
cd Seekdb-SDU-course_project
git fetch origin
git switch -c feat/your-task origin/develop
```

成员先阅读分工与契约，在自己的分支开发，经 PR 合入 `develop`，负责人集成到 `main`。当前分支规范是团队约定，未配置 GitHub 强制保护。
