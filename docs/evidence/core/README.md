# 核心框架验证记录

日期：2026-12-13。运行环境：Ubuntu 24.04 / Python 3.12 / embedded SeekDB，依赖见 backend/requirements.lock.txt。

## 自动化验证

`python -m pytest tests/integration -q --junitxml=runtime/core-tests.xml`

结果：29 项通过，0 失败、0 错误、0 跳过。测试实际创建独立 SeekDB SQL 数据目录，验证身份表、账号创建事务、重复账号竞争、登录会话持久化、退出失效、账号禁用、权限与 CSRF、输入错误、统一错误格式及服务适配入口。原始 XML 留在本地 runtime，公开摘要见 test-summary.json。

书目与借阅用例验证的是联调样例及接口行为；不能据此认定真实借还 SQL 的库存并发控制已经通过。语义接口验证的是未接入时的明确错误响应。

## 浏览器验证

实际完成读者登录、筛选书目、查看详情、借书、续借、归还；管理员创建读者、编辑借阅额度、启停账号；语义入口显示服务接入提示。浏览器错误与警告日志为空。

| 图片 | 内容 |
| --- | --- |
| [login.jpg](login.jpg) | 登录页 |
| [catalog.jpg](catalog.jpg) | 读者馆藏页，显示联调样例标识 |
| [my-loans.jpg](my-loans.jpg) | 本人借阅及归还结果 |
| [reader-management.jpg](reader-management.jpg) | 管理员读者管理 |

图片仅使用演示账号，不包含随机密码、本机路径或真实成员姓名。
