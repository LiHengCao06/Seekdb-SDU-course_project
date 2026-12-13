# 环境布局与清理说明（公开版）

本文件只记录可公开的通用布局。精确磁盘路径、配置原状与哈希、本机文件大小、原始执行日志只保存在本地 runtime/environment-inventory.json 和 runtime/private-lab-records/LOCAL_ENVIRONMENT.full.md，不上传公开仓库。

## 已验证环境

Ubuntu 24.04.5 LTS / WSL2，Python 3.12.3，独立 .venv，课程固定 pyseekdb 1.4.0.post1。实际 pylibseekdb 1.4.1.post2，完整依赖见 labs/lab0/requirements.lock.txt，pip check 通过。实验 0 基准与三个任务在迁移交换文件、重启后复验通过。

## D 盘布局原则

2026-12-13 新增核心应用独立环境 `~/seekdb-labs/library-core/.venv` 与数据库 `~/seekdb-labs/library-core/database`，均位于 D 盘的现有 WSL 虚拟磁盘。依赖锁定在 backend/requirements.lock.txt，服务仅监听 127.0.0.1:8766。实验 0 的虚拟环境和数据保持独立；本机清单同步记录了新环境、凭据文件与停止方式。

- Linux 虚拟磁盘与离线安装包位于 D 盘的专用目录，排除 Git 跟踪。
- Python 环境、pip/apt 缓存、实验数据库位于该 Linux 虚拟磁盘内部，因此大文件实际占 D 盘。
- WSL swapFile 使用 D 盘独立 ASCII 路径，避免默认落入 C 盘 Temp；虚拟容量不等于实际文件占用。
- Windows 必要注册信息及小型 .wslconfig 按系统约定保存在用户配置位置。swapFile 是全局 WSL2 设置，不是单一发行版设置。
- 安装过程中产生的两份失败下载缓存已核对来源后清理。原有发行版未修改。
- 不重新安装已有 Windows WSL 组件、Windows Python 或编辑器。未来新增模型、服务和环境时同步更新本地清单。

## 实验结束后的清理顺序

1. 备份代码、报告、证据；要保留数据库内容时先逻辑导出。
2. 对照本地清单核实发行版名称、注册 BasePath 和用途，不能仅凭同名推断。
3. 终止本项目进程和发行版；确认不再需要其中数据后才注销该发行版。注销会永久删除其虚拟环境、依赖和数据库，不对原有发行版操作。
4. 需要释放全局交换文件时先关闭其他 WSL 工作，再关闭 WSL 虚拟机。
5. 按清单恢复配置：仅在 .wslconfig 内容仍完全等于本次新增内容时移除该文件；如已有其他设置，只移除项目新增项并保留其他内容。
6. 核对绝对目标路径后，删除本项目的离线安装包、已注销发行版的残留和专用交换文件；不递归删除共享 WSL 根目录或项目源码。
7. 检查发行版列表、安装文件和交换文件，保留报告与 Git 源码。不要先直接删 VHDX，避免残留失效注册项。

这些是未来清理步骤，本次没有卸载可用实验环境。默认交换文件路径可能在恢复配置后重新落入 C 盘，仍坚持 D 盘时应保留有效的 D 盘设置。

官方参考：

- https://learn.microsoft.com/windows/wsl/basic-commands
- https://learn.microsoft.com/windows/wsl/wsl-config
