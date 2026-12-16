# 数据库初始化

在仓库根目录使用后端锁定依赖环境运行。通过环境变量或本地 .env 指定目标数据库。演示数据只放入新的专用库。

```bash
python -m sql.init_library
LIBRARY_DB_NAME=library_a_demo LIBRARY_DATA_DIR="$HOME/seekdb-labs/a-demo/database" python -m sql.init_library --seed
python -m pytest tests/integration/test_loan_queries.py -q -s
```

001 创建身份表和业务表，可重复执行。已有不兼容结构需要审核后的迁移，CREATE TABLE IF NOT EXISTS 不会修改旧定义。002 使用固定 ID 和禁用的样例读者，重复执行会报唯一键冲突并回滚；生产库只运行 001。样例读者不可登录，演示管理员使用核心 runbook 建立。003 在 002 的固定数据上运行查询示例和 EXPLAIN。

不使用初始化器时，在已选择的 UTF-8 目标库依次执行 001、002（可选）和 003；以开启“首个错误即停止”的方式执行，002 失败时回滚当前连接。

数据库字典与库存、软删除、索引等约定见 [数据库设计](../docs/DATABASE.md)。004 与借阅写入由负责人维护。

## 独立验收管理页

在 Linux / WSL 中用 `python -m tests.db.preview` 创建临时 SeekDB 并注册 A 的两个路由。打开 [本机登录页](http://127.0.0.1:8767/)，用本地 `runtime/loan-preview.json` 中的随机账号登录，再进入 [借阅管理](http://127.0.0.1:8767/assets/admin/loans/index.html)。输入读者编号 1001，选择“已归还”，应只显示 403。全馆统计独立于列表筛选。

预览使用临时库和真实会话，写入入口在负责人的服务接入前禁用。按 Ctrl+C 正常退出时清理临时库与账号文件。正式应用由负责人按交接说明注册路由并组合借阅服务。
