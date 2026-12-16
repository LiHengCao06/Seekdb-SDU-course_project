# 实验 3 · 中文语义查询

[结果与分析](RESULTS.md) · [实测汇总](metrics.json) · [逐题相关文档排名](ranks.json)

使用课程指导书中的 00–09 脚本。公开仓库提供提取、运行、核验工具和脱敏指标。复现需要本地课程资料，原文、权重、数据库和环境日志保留在本机。

## 环境

在 D 盘的 Ubuntu 24.04 WSL 中，从仓库根目录使用 Python 3.12。模型来自 [ModelScope 上的 BGE-small-zh-v1.5](https://modelscope.cn/models/AI-ModelScope/bge-small-zh-v1.5)，放在 `~/seekdb-labs/models/bge-small-zh-v1.5`。保留配置、分词器、1_Pooling/config.json 与 model.safetensors。权重 SHA-256 为 `354763b9b1357bc9c44f62c6be2276321081ed2567773608c0d0785b61d5a026`。

```bash
python3 -m venv ~/seekdb-labs/lab3/.venv
source ~/seekdb-labs/lab3/.venv/bin/activate
pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0+cpu
pip install -r labs/lab3/requirements.lock.txt
pip check
```

## 复现

已有教师脚本时直接将脚本目录交给 run.py。只有指导书时，先将代码部分保留缩进导出为 UTF-8 文本，每段以单独一行 python 00_…py 等命令起始。提取目标需为新目录。

```bash
python labs/lab3/extract.py ../_资料阅读/SeekDB教程_3.txt ~/seekdb-labs/lab3/scripts
# 核对提取的十个脚本后执行
python labs/lab3/run.py ~/seekdb-labs/lab3/scripts
```

每轮启动会输出独立的 run-* 目录，包含各步日志、data、output、SeekDB 库、ranks.json 和检查和。课程脚本 03 会重建当前目录下的同名库，因此请使用独立目录。每次运行占用额外磁盘空间。

核验脚本从每条 Top-10 ID 和相关性标注重算两种方法、三种问法、九个指标。可用 `python labs/lab3/verify.py <运行目录>` 单独复核。请使用正常 Python 模式以启用断言。ranks.json 的每个数组记录两篇相关文档在前十名中的名次，空数组表示均未命中。

## 指导书兼容处理

本地指导书第 06 步写出 text，07 和 08 读取 query_text，首次执行在 07 报 KeyError。运行器在 06 完成后仅为缺少 query_text 的记录复制 text 同值字段，保留原始脚本、向量、标签、距离和排名。课程示例使用带 CUDA 的 PyTorch，本机改用 CPU 构建，按教程在 CPU 上编码。
