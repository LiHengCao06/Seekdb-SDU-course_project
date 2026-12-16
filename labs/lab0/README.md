# 实验 0：环境配置与认识向量

依据课程实验 0 指导书，使用人工三维向量完成 SeekDB 基础操作，不下载模型、不调用大模型。实验 0 的环境检查、基础操作和三个任务已完成真实运行；证据页和截图见 [实验图片](../../docs/evidence/lab0/README.md)。

## 环境与安装

课程指定：Windows + WSL2 + Ubuntu 24.04、Python 3.12.x、独立 .venv、pyseekdb 1.4.0.post1。保留已有 Ubuntu 22.04，不替换其系统 Python。

本机环境已经安装到 D 盘，具体位置和未来清理方法见 [本机环境记录](../../docs/LOCAL_ENVIRONMENT.md)。不要再次执行自动安装命令。新机器需准备已核验的 Ubuntu 官方安装包，并明确 D 盘安装路径，例如：

```powershell
wsl --list --verbose
wsl --install --from-file 'D:\YourLab\ubuntu-24.04-amd64.wsl' --name Ubuntu-24.04 --location 'D:\YourLab\Ubuntu-24.04' --no-launch
```

首次使用新发行版时按提示完成 Linux 用户设置。在 Ubuntu 24.04 终端执行：

```bash
cat /etc/os-release
python3 --version
sudo apt update
sudo apt install -y python3-venv python3-pip
mkdir -p ~/seekdb-labs/lab0
python3 -m venv ~/seekdb-labs/lab0/.venv
source ~/seekdb-labs/lab0/.venv/bin/activate
cd '/mnt/d/your-project/labs/lab0'
python -m pip install -r requirements.lock.txt
python 00_check_env.py
python 02_run_all.py
```

队友在自己的克隆路径运行时调整 cd。VS Code 建议安装 WSL/Python 扩展并从 Ubuntu 中 `code .` 打开，核对左下角 WSL: Ubuntu-24.04 和 .venv 解释器。

requirements.txt 仅指定课程 SDK；requirements.lock.txt 保存本次完整通过实测的依赖版本，用于复现。默认自动安装可能把下载缓存和交换文件放 C 盘，须按本机环境记录核对并明确 D 盘路径。

## 脚本与预期

| 文件 | 内容 |
| --- | --- |
| 00_check_env.py | Linux、Ubuntu、Python、虚拟环境、两个 import 和课程 SDK 版本检查 |
| 01_seekdb_basics.py | 创建 Database/Collection、add/get/query/update/upsert/delete；关键结果断言 |
| 02_run_all.py | 环境、基准、三个变式任务顺序执行，保存 stdout/stderr 和 summary.json |

基准向量：apple=[1,0,0]，banana=[0.95,0.05,0]，database=[0,1,0]。dimension=3、distance=l2、embedding_function=None；初始数量 3；查询排序 apple→banana→database；更新 apple 后 score=100/color=red；upsert orange 后 4 条；删除 database 后剩 apple/banana/orange。

单独运行变式：

```bash
python 01_seekdb_basics.py --query-target database
python 01_seekdb_basics.py --query-target banana
python 01_seekdb_basics.py --filter score95
```

三个任务分别验证 database 第一、banana 第一、更新之前 score>=95 返回 apple/database。通过参数选择避免来回修改源代码。

每次使用 WSL 的 ~/seekdb-labs/lab0/runtime 下独立目录，不自动删除已有数据库，不污染图书馆业务库。数据库不放在 Windows 挂载盘或 Git 中；原始日志保存在本地 labs/lab0/evidence/<UTC时间>/ 下，不上传公开仓库。需要清理时先关闭进程、核对绝对路径，再仅删除明确的实验目录。

## 报告证据

已保存环境检查、维度 3/Embedding Function None、初始数量 3、第一次查询、最终三条记录和三个修改任务的实测输出展示页截图。图片由浏览器截取真实 stdout 展示页，原始日志本地留存，路径脱敏；图像不冒充 VS Code 或终端界面。

理论欧氏距离 apple/banana≈0.07071，apple/database≈1.41421；脚本原样保存 SDK 距离。若数据库实际返回平方距离等差异，需要按实测解释，不能手改日志迎合参考数值。

## 参考

课程提供的《SeekDB 实验0：环境配置与认识向量》为主要依据。

- 微软 WSL 命令：https://learn.microsoft.com/windows/wsl/basic-commands
- 固定 SDK：https://pypi.org/project/pyseekdb/1.4.0.post1/
