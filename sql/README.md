# SQL 预留

队友 A 按 docs/DATABASE.md 提交 schema、seed、queries，负责人提交 004_transactions.sql。仅在目标数据库验证后记录为可运行。当前尚未提交 SQL，禁止在已有非测试库默认执行 DROP DATABASE。

负责人已实现的身份表基线见 backend/app/sql/auth.sql（users/readers/auth_sessions）。A 的业务 DDL 与此保持兼容，不能覆盖账号、改字段含义或另建明文密码体系；迁移须 review。
