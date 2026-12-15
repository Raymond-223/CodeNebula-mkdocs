---
title: Linux & Development Environment
---

# Linux & Development Environment

## Introduction

分析脚本在笔记本运行正常，登录服务器后却提示找不到命令。问题通常发生在程序之外：工作目录、用户权限、解释器和环境变量共同决定了运行环境。本章解决如何建立一个可诊断的远程工作现场。适用 Linux 常见发行版及 Bash；Windows 可以通过 WSL2 学习相同命令，具体实验室环境需入组后确认。

## Files, Users & Processes

Linux 将目录组织为从 `/` 开始的树，`/home` 存放普通用户数据，`/etc` 存放系统配置，`/var` 通常容纳日志和可变数据，`/tmp` 不能作为长期存储。绝对路径从根开始，相对路径从当前工作目录开始。Windows 的盘符、路径分隔和大小写惯例不同；Linux 文件名通常区分大小写。脚本应接收路径参数，不能把个人主目录写死。

Shell 是解释命令的程序，终端只是输入输出界面。Shell 解析引号和通配符后启动进程；进程继承一份环境变量。`PATH` 是寻找可执行文件的目录序列，不控制 Python 包搜索，也不会替你选择正确虚拟环境。`command -v python` 与 `python -c 'import sys; print(sys.executable)'` 分别检查命令解析和实际解释器。子进程修改环境不会反向修改父 Shell。

文件有所有者、所属组和其他用户三组权限。文件的 `r/w/x` 分别控制读取、修改和执行；目录的 `x` 表示穿越，`r` 表示列出名字，`w` 与 `x` 配合允许增删目录项。删除文件主要受父目录权限控制。共享数据应按组授权，`chmod 777` 会让不可控修改成为可能。创建用户属于管理员职责，学习者应先用 `id`、`groups` 理解当前身份，再申请加入合适的组。

## Pipes & Redirection

进程默认拥有标准输入、标准输出和标准错误三个通道。`|` 把左侧标准输出连接到右侧标准输入，错误不会自动进入管道；`>` 截断目标文件，`>>` 追加。因而分析结果和诊断日志应该分开保存。`find` 定位文件、`rg` 查文本、`head` 抽样、`sort` 排序、`uniq -c` 统计重复行，组合它们往往比写临时程序快。对带引号的 CSV 不要用按逗号切分的 `awk` 代替正规解析器。

以下独立 Bash 示例在临时目录创建教学日志，统计正常记录；失败时退出，并用 `trap` 清理临时资源。

```bash
#!/usr/bin/env bash
set -euo pipefail
task_dir=$(mktemp -d)
trap 'rm -f "$task_dir/run.log"; rmdir "$task_dir"' EXIT
printf 'OK event=1\nERROR event=2\nOK event=3\n' > "$task_dir/run.log"
awk '/^OK / {n++} END {print n+0}' "$task_dir/run.log"
```

输出为 `2`。`set -e` 有条件语句等例外，不是完整错误处理；`pipefail` 让管道中的失败可见。对真实文件做覆盖操作之前，先检查目标路径。

## Read the Shell Example Line by Line

`mktemp -d` 创建一个名字不会与常规已有目录冲突的临时目录，命令替换将其路径保存到task_dir。双引号确保含空格的路径仍是一个参数。`trap ... EXIT` 给Shell登记退出时执行的清理动作，单引号使变量留到执行清理时再展开；它覆盖普通退出，但不能保证在强制终止或断电时清理。

`printf` 把三条模拟记录写进日志，`>`是覆盖写入。awk逐行读取文件，`/^OK /`匹配以OK和空格开头的行，每命中一行就使n增加；END在输入读完后运行，输出`n+0`确保没有命中时得到0。最后的rm仅删除明确的临时日志，rmdir只移除已空目录。这里的清理策略适合此短例，不能替换成对未知路径的递归删除。

## Diagnose the Interpreter Before Reinstalling Packages

`set -u`使未设置变量的展开报错，有意允许缺省值时用`${name:-default}`。`source env.sh`在当前Shell执行，能够修改当前PATH；`bash env.sh`启动子Shell，环境变化不会反向传播。venv激活脚本把环境的bin目录放到PATH前面，因此后续python通常指向它，但Python包位置仍由该解释器和其路径配置决定。

一次诊断可按顺序执行pwd、command -v python、python -c 'import sys; print(sys.executable)'、python -m pip --version、python -c 'import numpy; print(numpy.__version__)'。例如短命令解析到/usr/bin/python，而目标包装在项目.venv中，先source .venv/bin/activate，再重复后三项确认解释器与安装位置一致；不要先向系统Python重复安装。最后保留命令、stderr和退出码，才能区分路径错误与包自身导入失败。

## Remote Work & Resource Diagnosis

Secure Shell（SSH）建立经过认证和加密的远程会话。首次连接要通过可信渠道核对主机密钥指纹；客户端密钥是身份凭证，不应提交仓库。连接命令是 `ssh user@host`，其中用户和主机必须替换为管理员提供的值。用 SSH 配置别名固定端口和身份文件，长任务可在 `tmux` 会话中运行，但仍需日志和退出状态记录。

进程是程序的一次运行，进程标识符（Process ID，PID）用于定位。`ps -ef` 看关系，`top` 看瞬时资源，`free -h` 看内存，`df -h` 看文件系统容量，`du -sh` 看目录占用。CPU 满可能是计算，低 CPU 加高等待可能是 I/O；不能仅凭一个百分比下结论。先发 `SIGTERM` 请求程序清理退出，只有无法退出且确认对象后才考虑 `SIGKILL`，后者不会执行清理逻辑。

## Engineering Applications

Linux 适合科研服务器，是因为远程操作、脚本组合、权限隔离和进程管理能形成统一的自动化环境；它不会自动让算法更快。一次运行应记录工作目录、解释器、依赖、命令、标准错误和退出码。后续 [工程工具链](04-engineering-toolchain.md) 将这些信息纳入构建和测试，[可复现科学计算](../05-research-engineering/01-reproducible-computing.md) 将它们纳入实验记录。

## Limitations & Self-check

不要把环境变量误认为秘密保险箱，也不要从网络复制未知脚本直接执行。自查：如果绝对路径能运行而短命令不能运行，先检查什么？如果文件不可删除却可修改，应该检查文件还是父目录？答案分别是 `PATH` 和父目录权限。

## Sources

- [Linux 文件系统层次文档](https://man7.org/linux/man-pages/man7/hier.7.html)：目录约定。
- [Bash 使用手册](https://www.gnu.org/software/bash/manual/bash.html)：展开、管道与错误行为。
- [OpenSSH 客户端手册](https://man.openbsd.org/ssh)：认证和远程会话。

## Learning Connections

[Domain Overview](index.md) · [Next: Modern C++ for Scientific Software](02-modern-cpp.md)
