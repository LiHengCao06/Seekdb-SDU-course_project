# 页面

frontend/reader 为负责人读者门户，frontend/shared 为样式与 API 客户端，随 FastAPI 同源提供，无需 Node 构建。

读者可查书、查看详情、办理样例借还续借、管理本人记录和访问语义入口；管理员可管理真实 SQL 读者账号。A/B 的业务服务按 docs/INTEGRATION.md 接入，页面 URL 和 DTO 不变。

管理图书、借阅/统计的其他页面由对应队友新增，不改写 shared 鉴权或自行保存密码。样例模式始终显示联调提示。
