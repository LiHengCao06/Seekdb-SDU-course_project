# 核心后端

已实现 FastAPI 框架、真实 SeekDB SQL 身份/会话/读者管理、统一鉴权与错误、业务适配端口和读者页面。

- [启动与测试](../docs/CORE_RUNBOOK.md)
- [接口 v1](../docs/API_CONTRACT.md)
- [队友接入](../docs/INTEGRATION.md)

在仓库根目录运行 `python -m backend.app.manage init-demo` 和 `python -m backend.app.manage serve --demo`。示例业务不代替关系事务和语义检索实现；账号密码在本地 runtime 文件中。
