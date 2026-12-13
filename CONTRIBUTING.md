# Git 协作规范

## 分支与合并责任

| 分支 | 用途 | 合并方式 |
| --- | --- | --- |
| `main` | 可验收基线；初始化后不直接开发 | 负责人从 develop 集成 |
| `develop` | 三人集成与联调 | 负责人审核 PR |
| `feat/backend-core` | 负责人：框架、鉴权、读者端、借阅事务与语义检索 | PR → develop |
| `feat/database-sql` | 队友 A：SQL 001–003、借阅查询与统计 | PR → develop |
| `feat/frontend` | 页面预留，按三份任务书划分文件 | PR → develop |
| `feat/semantic-search` | 队友 B：图书管理与同步任务 | PR → develop |
| `docs/team-space` | 交流区预留；优先用个人 docs 分支 | PR → develop |

预留分支从初始化基线创建，开始任务前同步 develop。可新建 `feat/<task>`、`fix/<task>`、`docs/<person>-<topic>`。不要多人写同一分支。

## 开工前 pull

```bash
git status
git fetch origin
git switch develop
git pull --ff-only origin develop
git switch feat/database-sql
git merge develop
```

若任务分支尚未创建：`git switch -c feat/<task> develop`。本地有改动先提交或妥善暂存，再切换；`--ff-only` 失败先检查分叉，不强制覆盖。

## 提交与 push

```bash
git diff
git add sql/ docs/DATABASE.md
git diff --cached
git commit -m "feat(db): add initial library schema"
git push -u origin feat/database-sql
```

- 按实际路径暂存，不盲目 `git add .`；一个提交解决一件事。
- 格式：`feat|fix|docs|test|chore(scope): 简短说明`。
- 不提交密码、API Key、真实个人资料、虚拟环境、模型、数据库目录或整套老师参考报告。
- 初始化后不直接 push main/develop；共享分支不用 `push --force` 或 `reset --hard`。
- 文本统一 UTF-8。字段、接口、依赖和业务规则变更须负责人审核并同步文档。

## PR 与冲突

push 后创建目标为 develop 的 PR，填写模板中的任务、改动、实际验证结果和未完成项。SQL、权限、事务、契约与依赖必须负责人审核。负责人确认后合并；阶段稳定后再将 develop 合入 main。

冲突在自己的功能分支处理：`git fetch origin`，`git merge origin/develop`，逐项解决并验证，再提交。SQL/接口冲突先与负责人确认，不整文件覆盖。未合入的同伴分支不能作为隐含依赖。

idea/review 使用 communication 下的一人一文件，仍通过分支 → PR → develop。只有负责人确认的决策才生效。这些是团队约定，当前没有远端强制保护或强制审批。
