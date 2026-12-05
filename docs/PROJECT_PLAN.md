# 项目路线与架构

## 目标与状态

基于 SeekDB 的学院智能图书借阅管理系统，三人完成，先 SQL 与业务闭环，再语义检索。实验 0 已完成真实运行与截图取证；后续按 [三人任务书](tasks/README.md) 推进。

## 架构

```mermaid
flowchart LR
  UI[双角色页面] --> API[FastAPI 路由与鉴权]
  API --> SERVICE[业务服务：权限与借还事务]
  SERVICE --> SQL[PyMySQL 仓储层]
  SQL --> DB[(SeekDB 业务关系表)]
  API --> SEARCH[检索适配层]
  SEARCH --> VECTOR[(SeekDB 检索数据)]
  SEARCH --> SQL
  SQL --> OUTBOX[(事务内同步任务)]
  OUTBOX --> WORKER[任务消费与重试]
  WORKER --> VECTOR
```

- 暂定 Python 3.12、FastAPI、PyMySQL、普通 HTML/CSS/JavaScript，不引入微服务和消息队列。
- 教程按本地指导书：WSL2 + Ubuntu 24.04、Python 3.12、pyseekdb 1.4.0.post1，实验 3 使用本地 BGE。应用版本经 M0 验证后固定，不盲目追最新。
- 优先 SeekDB SQL 管业务表；metadata 不能替代关系模式。
- M0 验证 SQL/Collection 连接、DDL、约束、事务回滚、行锁、并发与版本适配；统一实例路线受阻时先写 ADR，仅在教师认可后改用 MySQL 业务库 + SeekDB 检索库，不能静默换库。
- 每请求独立数据库连接与事务，登录用户和事务状态不能放在会被并发覆盖的全局变量。
- 表结构、API、业务规则、依赖与合并权归负责人，队友依契约开发。

官方文档说明 SeekDB 支持 SQL/SDK、MySQL 驱动、ACID 和 MVCC；课程固定版本的具体行为仍需本机验证：

- https://docs.seekdb.ai/seekdb/develop-overview/
- https://docs.seekdb.ai/seekdb/seekdb-overview/
- https://github.com/oceanbase/seekdb

## 阶段与完成门槛

| 阶段 | 工作 | 完成门槛 |
| --- | --- | --- |
| M0 | 实验 0、技术验证、ER/关系表与契约确认 | 环境记录；真实 CRUD/约束/回滚/锁测试；契约 v1 由负责人确认 |
| M1 | 登录、维护、借还续借、查询统计与异常 | 两角色闭环；JOIN/聚合；回滚和并发争借测试通过 |
| M2 | 实验 3、BGE、业务向量索引、过滤和同步 | 结果关联真实图书；增改删/下架验证；真实指标与失败分析 |
| M3 | 丢失损坏流程补齐、测试、报告、录屏 | 空库可复现；必做项有证据；成员能解释核心实现 |

阶段性报告可先完成需求、ER 和关系模式，不等 M1 完工；不得虚构测试通过。具体日期依本次课程通知另填，不按旧大纲推算。

## 业务范围

单馆、按书目汇总库存，不做逐册条码。读者可自助借还续借，管理员可代办并记录操作人。丢失/损坏登记处理和库存调整，不接支付。

建议 60–100 种有简介的图书、多类别/作者、两个读者和一个管理员，以及可借、借空、逾期、丢失损坏数据；此数量是团队建议。日期规则由服务端统一，存储与显示时区须明确。

## 演示链

读者登录 → 语义找书 → 借阅并展示 SQL 变化 → 重复借阅失败 → 两人争借最后一本 → 切换用户验证隔离 → 归还/续借 → 管理员 JOIN/统计 → 修改/下架并验证检索更新。
