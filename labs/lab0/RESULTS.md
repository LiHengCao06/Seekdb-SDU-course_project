# 实验 0 实测结果

实测 UTC：20261205T110908Z；本地时区 Asia/Singapore。基准和三个任务均在真实 SeekDB 上执行，未使用 mock。

环境：Ubuntu 24.04.5 LTS，Python 3.12.3，pyseekdb 1.4.0.post1，pylibseekdb 1.4.1.post2。独立 .venv，pip check 通过。

## 检查结果

| 场景 | 实际排序/过滤结果 | 最终 ID | 结果 |
| --- | --- | --- | --- |
| environment | 环境各项符合课程要求 | — | PASS |
| baseline | apple → banana → database | apple, banana, orange | PASS |
| task1_database | database → banana → apple | apple, banana, orange | PASS |
| task2_banana | banana → apple → database | apple, banana, orange | PASS |
| task3_score95 | 过滤：apple, database | apple, banana, orange | PASS |

基准：维度 3，Embedding Function 为 None；初始 3 条，更新 apple 为 score=100/color=red；upsert 后 4 条，删除 database 后 3 条。

基准实际距离：[0.0, 0.07071068720656838, 1.4142135623730951]，与欧氏距离约 0、0.07071、1.41421 相符。

## 证据与隐私

两次原始 stdout/stderr、环境检查和带本机执行路径的 summary.json 保存在本地 labs/lab0/evidence，不提交公开仓库。

[脱敏结果摘要](public-results.json) 从原始结果生成，保留时间、返回数据、检查结果与退出码，移除本机命令与绝对路径。没有修改排序、距离、数量或通过状态。

完整依赖快照见 [requirements.lock.txt](requirements.lock.txt)。精确安装位置与恢复信息另存本地 runtime；公开环境说明仅给出通用布局。

## 图片与后续路线

实验 0 五张真实输出展示页截图见 [证据目录](../../docs/evidence/lab0/README.md)。后续实验与三人工作包见 [计划与任务书](../../docs/tasks/README.md)。
