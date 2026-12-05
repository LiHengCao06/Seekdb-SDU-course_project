# 团队交流区

交流内容随代码 push，按一人一文件减少冲突；不在同一大文件里抢写。idea 和 review 不是已生效的接口变更。

| 目录 | 内容 | 文件命名 |
| --- | --- | --- |
| ideas/ | 建议、问题、技术验证提案 | YYYY-MM-DD-作者-主题.md |
| reviews/ | 自查、跨模块 review、待修问题与复验 | YYYY-MM-DD-作者-主题.md |
| decisions/ | 负责人确认的架构/字段/规则决策 | ADR-编号-主题.md |
| handoffs/ | 任务交付、复现步骤、测试与阻塞 | YYYY-MM-DD-作者-任务.md |

## 提交方法

从最新 develop 建 `docs/<name>-<topic>`，复制 TEMPLATE.md 到相应目录填写，commit/push 后提 PR 到 develop。也可以随对应功能 PR 提交交接或 review。

review 写具体文件/接口、复现、预期与实际、严重程度、建议和处理状态；回答写在自己文件并链接原文。负责人确认后记录 decision。不要直接改他人的结论或将未确认 idea 当作实现要求。

不提交凭据、真实借阅隐私或整段含密钥日志。交流文件不得代替真实代码与测试。
