---
title: Python for Scientific Computing
---

# Python for Scientific Computing

## Introduction

一次性 Notebook 可以依赖之前单元格中的变量，批量分析脚本必须在全新进程中工作。本章以 Python 3.12 为基线，解释如何让数据处理的输入、输出和失败方式都可见。数组的内部运算另见 [Python 科学计算工具栈](../02-scientific-data/03-python-scientific-stack.md)。

## Program Structure & Environment

Python源代码模块通常表现为可导入的.py文件；也有内建模块和原生扩展模块。包把相关模块放在同一命名空间。入口只组织流程，解析、清洗、统计分别写成函数，避免导入时执行昂贵任务。`if __name__ == "__main__":` 让同一文件既能作为脚本运行，又能由测试导入。函数参数传入数据路径和配置，不能隐式依赖某个 Notebook 的执行顺序。

Virtual Environment（venv）隔离解释器的包安装目录；它不隔离内核、系统库或 GPU 驱动。创建后应使用该环境的 `python -m pip` 安装依赖，避免 `pip` 与 `python` 指向不同环境。直接依赖清单用于说明需求，完整版本快照用于复现已验证组合，两者作用不同。

列表适合可变序列，元组适合固定组合，字典适合按键查找，集合用于去重；大量同类型数值适合 NumPy 数组。类型提示是静态沟通和检查工具，`value: float` 不会在运行时阻止字符串进入。边界输入仍要验证类型、范围、单位和有限性。

## Create and Verify an Isolated Python Environment

先在项目目录执行`python -m venv .venv`。Bash激活用`source .venv/bin/activate`，PowerShell用`.venv\Scripts\Activate.ps1`。激活后执行`python -c "import sys; print(sys.executable)"`确认路径落在.venv，再`python -m pip install -r requirements-examples.txt`，最后`python -m pip check`核对依赖。无需激活也可直接调用环境内的python；退出激活用deactivate。依赖安装是有网络和磁盘副作用的操作，示例程序本身不会自动替读者安装包。

## Iteration & Resource Lifetime

迭代器每次提供一个元素，生成器通过 `yield` 保留暂停状态，因此可以边读边处理而不构造全文件列表。但生成器并不自动限制下游的内存：调用 `list(generator)` 仍会把全部数据物化。持有文件的生成器也应被消费完或明确关闭，不能让打开文件的生命周期变得不可预测。

Context Manager（上下文管理器）通过`__enter__()`进入，`__exit__(exc_type, exc, traceback)`退出。with的as绑定enter返回值；exit在正常和异常路径都执行，返回真值会抑制异常，普通资源包装通常应让异常继续传播。文件的exit关闭文件，数据库连接的exit管理事务，必须按对象协议理解，不能认为所有with都关闭对象。

下面是可独立运行的生成器示例，模拟逐行清洗；本例未实现坏行计数，只演示生成器，正式分析需另外记录拒绝原因。

```python
from io import StringIO
from math import isfinite
def values(lines):
    for line in lines:
        try:
            x = float(line)
        except ValueError:
            continue
        if isfinite(x):
            yield x
with StringIO("1.5\nbad\nnan\n2.5\n") as source:
    print(sum(values(source)))
```

输出 `4.0`。这段教学代码选择跳过坏行，真实分析必须把跳过数、原因和行号写入质量报告；否则“成功处理”可能只是悄悄丢掉大多数记录。读取真实文本文件使用 `with open(path, encoding="utf-8")`，二进制则用 `rb`，不能让系统默认编码改变数据解释。

## Understanding the GIL Through a Controlled Experiment

Global Interpreter Lock（GIL，全局解释器锁）是解释器对 Python 对象和字节码执行的一种全局同步机制，不是操作系统不允许线程并行。把两个纯 Python 求和任务放进两个线程，在默认 CPython 3.12 中并不会同时执行两条 Python 字节码流；等待网络或睡眠时线程可以释放执行机会。ThreadPoolExecutor管理固定上限的工作线程，把提交的函数调用分派给可用线程；map按输入顺序取回结果，with退出时等待收尾，它不自动终止卡死的函数。以下实验比较同一工作量的串行与线程版本，打印结果相等和各自耗时，而不预设哪个快。

```python
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter, sleep
def work(n):
    return sum(i * i for i in range(n))
start = perf_counter()
serial = [work(100000) for _ in range(2)]
t_serial = perf_counter() - start
start = perf_counter()
with ThreadPoolExecutor(2) as pool:
    threaded = list(pool.map(work, [100000, 100000]))
print(serial == threaded, t_serial, perf_counter() - start)
start = perf_counter()
with ThreadPoolExecutor(2) as pool:
    list(pool.map(sleep, [0.05, 0.05]))
print("I/O-like waiting:", perf_counter() - start)
```

第一段先固定输入、核对输出，再观察耗时；任务很小时调度噪声占比大，单次测量不能作为性能结论。第二段的 `sleep` 只模拟等待，不模拟完整网络；两次等待可以重叠，解释了监控接收线程为何仍有价值。CPU 密集任务是否该迁移多进程，还要考虑启动和数组传输成本。NumPy 内部计算、不同 Python 实现和可选无 GIL 构建不受这个实验同样约束，不能把本结论扩展为“Python 永远不能多核”。

pybind11 是将 C++ 函数和类型暴露给 Python 的绑定库，不是自动加速所有 Python 代码的编译器。正确的协作顺序是先定位热点，再把稳定的计算接口实现为原生函数，最后明确数组所有权和 GIL 释放规则；如果 C++ 保存了已经失效的 Python 缓冲地址，性能优化反而引入悬空访问。

## Error Contracts & Native Collaboration

异常处理应局部、具体。格式错误可以隔离到坏记录，输入文件不存在则通常应该终止整次任务；`except Exception: pass` 会把编程错误伪装为数据缺失。资源用上下文管理器关闭，输出先写临时文件、验证后替换，避免失败留下半份“最终结果”。错误信息应包含文件和记录标识，避免打印凭证及整段敏感数据。

Python 调 C++ 可以使用 PyROOT、pybind11 绑定，也可通过子进程调用稳定命令行接口。绑定减少进程间序列化开销，但要处理 Python 对象与 C++ 内存的生命期。子进程容易隔离崩溃，但要检查返回码并传递结构化参数。默认 CPython 3.12 的 Global Interpreter Lock（GIL）限制同一进程同时执行 Python 字节码；I/O 线程仍有用，部分 NumPy 原生操作会释放 GIL。CPU 密集纯 Python 可考虑进程，不能靠增加线程数推断加速。

## Trace a Generator and a Context Manager

调用含yield的函数时先得到生成器对象，函数体并未一次执行完；第一次next才开始读行，遇到yield返回一个值并保留局部状态，下一次next从暂停处继续。for循环帮调用方反复取值直到结束，因此可以边读边清洗；改成list会耗尽生成器并存下全部结果，失去内存优势。

with先进入上下文，正常或异常离开时执行退出动作，适合文件与锁等资源。不过“退出做什么”由对象定义：文件上下文会关闭文件，SQLite连接上下文主要处理事务而不会自动关闭连接。线程池上下文会等待已提交工作按策略收尾，也不会神奇取消无限阻塞任务。线程池的分派与结果顺序见前面的首次使用说明。

## Observe Suspension and Context Exit

对前面输入调用`g=values(source)`时尚未读取；第一次next读1.5并暂停在yield，第二次next从yield后恢复，跳过bad和nan，读2.5再次暂停；第三次next读到结束并抛StopIteration，for会处理这个结束信号。暂停保留line、x及迭代位置，不是从函数首行重来。



## Engineering Applications & Self-check

一条可靠流水线应该能回答：读了几条、拒绝几条、输出几条、用什么参数？将这些量写入运行报告，再用 [可复现科学计算](../05-research-engineering/01-reproducible-computing.md) 的清单固定环境。自查：把生成器改成列表后，峰值内存为什么随输入增长？如果 `float("nan")` 不抛异常，应该在哪一层拒绝它？

## Sources

- [Python 3.12 教程](https://docs.python.org/3.12/tutorial/)：模块、数据结构、异常和生成器。
- [Python 虚拟环境文档](https://docs.python.org/3.12/library/venv.html)：环境隔离边界。
- [Python 线程文档](https://docs.python.org/3.12/library/threading.html)：线程与 GIL。

## Learning Connections

[Domain Overview](index.md) · [Previous: Modern C++ for Scientific Software](02-modern-cpp.md) · [Next: Engineering Toolchain](04-engineering-toolchain.md)
