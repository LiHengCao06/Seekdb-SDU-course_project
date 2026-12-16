# 核心接口验证

在锁定的 WSL Python 环境、仓库根目录执行 `python -m pytest tests/integration -q`。身份与会话用真实 SeekDB SQL 临时库；书目与借阅用显式 memory fixture 验证页面契约，不当作 A 的事务/并发结果。

覆盖登录/密码哈希、退出与重放、CSRF/来源、角色与本人数据隔离、读者创建与修改、并发重复账号、真实库重启持久化、业务错误、factory 替换与缺失模块。原始 XML 保存在本地 runtime，不上传机器路径。

A 在 tests/db 与自己的集成文件补 SQL 事务和并发；B 在 tests/search 补真实检索与同步评价。不要把 mock 通过写成真实业务通过。
