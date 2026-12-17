# 整合版交接

基线为 A 的 39d97a2、B 的 8487588 和负责人分支 b0b6884。开发分支 feat/library-integration，启动见[仓库首页](../../README.md)。原有 manage serve --demo 保留为内存联调入口。

- A 的 001_schema.sql 创建业务表，LoanQueries 提供本人查询。Loans 在同一个事务中先锁读者、后锁书，校验库存和额度。借出以 operator_id 和 request_id 防重，归还只加一次可借数，丢失损坏扣总量并保留说明。
- B 的 CatalogService 管理书目，增改和下架同时登记版本任务。SyncWorker 每隔约两秒处理一批。模型使用实验 3 的本地 BGE，编码书名和简介。入库前再锁书核对版本。独立运行 worker 前先停止嵌入式服务。
- Search 在同一业务库创建 book_vectors，book_id 为主键，content_version 对应图书版本，embedding 为 VECTOR(512)。查询使用 SeekDB l2_distance 精确排序，按上架状态、版本、类别、实时库存过滤。新版向量写入前旧版本暂不显示。适用于当前小规模示例，未做大规模性能评估。
- 首次启动可在图书管理页查看同步任务。若既有图书缺失向量，可点重建并检查失败原因。实时状态见 /api/system，三个组件均应为 connected。管理员用 /api/admin/loans 和 /api/admin/stats/loans 查询，用 POST /api/admin/loans/{id}/resolve 登记 LOST 或 DAMAGED 和 resolution_note。
- [测试](../../tests/integration/test_library.py) 使用隔离数据库。运行 `python -m pytest tests/integration -q`，向量用例需要本地模型。演示时先查书，借走最后一本，再勾选仅可借，随后归还并核对库存。
