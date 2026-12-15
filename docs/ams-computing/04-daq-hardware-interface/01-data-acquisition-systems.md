---
title: Data Acquisition Systems
---

# Data Acquisition Systems

## Introduction

设备产生数据并不等于分析程序获得了数据。Data Acquisition（DAQ）负责将设备产生的观测转为带有边界、时间和质量信息的可用数据流。本章只讨论软件路径，不解释探测器或模拟电路。

## From Device to Software

教学模型中，设备产生记录，Firmware 将记录装帧，传输接口送入驱动缓冲，用户态程序读取并解析，再把有效 Event 交给处理和存储。Event 是业务数据单元，底层一次 DMA 块、一次网络读取不一定对应一个 Event。Buffer 是吸收速率差的有限存储，Data Stream 则是随时间持续到达的记录序列。

![学习用通用 DAQ 数据流](../assets/diagrams/daq.svg)

采集软件至少应分离输入适配器、帧解析、完整性验证、业务处理和持久化。解析错误应携带原始偏移与拒绝原因；不要将格式损坏直接替换成数值零。控制配置需有版本并在采集开始时固定，运行中修改则要记录生效序号，避免同一文件混用不可追溯配置。

## Throughput, Buffer & Latency

若每个事件有效负载 $P$ 字节、协议开销 $H$ 字节、事件率 $f$ 次/s，忽略链路额外开销时吞吐需求为 $R=f(P+H)$。例如 $P=48,H=16,f=10000$，需求为 640000 B/s，约 0.64 MB/s；将链路标称 bit/s 换为 B/s 必须除以 8，反向把 B/s 换为 bit/s 才乘以 8，不能混用 MB 和 MiB。例如100 Mbps（十进制）除以8等于12.5 MB/s理论字节速率，不是800 MB/s。实际还要计入封装、调度、磁盘刷写和突发余量。

若下游暂停 $\tau$ 秒而设备仍以固定 $R$ 产生数据，至少需要 $B\ge R\tau$ 的空闲缓存。例如上述流暂停 0.5 s，积压约 320 kB。若已有Q字节积压，总容量至少Q+Rτ；例如已有100kB，上述暂停需要总容量至少420kB。采样率是设备每秒观测次数，吞吐是每秒通过某边界的字节/记录量，延迟是一条记录等待多久，三者不可互换。这个估算假设输入不突发，真实容量需按高水位和最坏突发验证。队列加大可以容纳短暂停顿，也可能增加端到端延迟；缓存不能解决长期服务率不足。

Latency 指一条事件从产生到被处理或落盘的时间，终点必须明确。高 Throughput 不意味着低 Latency，批量写盘可以提高吞吐却增加等待。采集、验证、保存分别记录计数和时间，才能定位瓶颈。

## Loss Accounting & Integrity

序号间隔说明观测序列不连续，但可能来自丢包、主动筛选、设备重启或乱序。每个会话记录起止序号与总数，区分接收、校验失败、重复、乱序、策略丢弃和保存成功。若来源本就没有传来，只有接收端计数不能证明源端没有产生数据；需要发送端计数、检查点或清单对账。

文件收尾时写入总条数和校验信息，关闭后重读抽查。故障恢复需要知道最后一个完整持久化事件，而非最后一个进入内存的事件。不能在尚未落盘时向来源承诺永久保存。磁盘缓存、刷写和断电语义应按目标系统确认。

## What Persisted Means

对缓冲文件，write先交给语言运行时缓冲，flush将它交给操作系统；fsync请求操作系统把该文件数据及必要元数据同步到持久介质。write返回、flush返回都不自动等于能承受断电；fsync的真实保证仍依文件系统、设备缓存和平台实现。新文件命名或原子替换的目录项耐久性还可能需要同步父目录，下面只演示文件本身，不冒称完整事务。

```python
import os, tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as task_dir:
    path = Path(task_dir) / "durable-demo.bin"
    with path.open("wb") as stream:
        stream.write(b"simulated record\n")
        stream.flush()
        os.fsync(stream.fileno())
    assert path.read_bytes() == b"simulated record\n"
```

SQLite commit让事务达到配置约定的提交边界。以WAL模式为例，synchronous=FULL在每次提交后同步WAL；NORMAL通常在检查点等阶段同步，能维持一致性但断电可能回退近期提交，不能宣称每次commit同样耐久。启动时读取journal_mode和synchronous实际值并写入记录，不只发送PRAGMA后假定成功。Persisted ACK必须说明承受进程崩溃还是断电、采用何种同步及存储故障模型，不能把一次测试重读成功等同所有故障下不丢数据。参考[SQLite同步配置](https://www.sqlite.org/pragma.html#pragma_synchronous)。

![从用户缓冲到持久介质的确认边界](../assets/diagrams/storage-persistence.svg)

采集数是来源产生记录数；接收字节数不等于帧数；有效数是解帧并通过质量验证的记录数；保存数只在持久化成功后增加。各计数的单位与观测边界必须保留。

## Engineering Applications & Self-check

先用固定速率模拟器测量吞吐和队列峰值，再暂停消费者验证容量估算，最后注入坏帧和丢序号。最小协议及恢复由 [设备通信与协议](02-device-communication.md) 定义，队列策略由 [并发与实时数据处理](../03-monitoring-systems/03-concurrency-real-time-processing.md) 定义。自查：若每秒收到一万条却只存了九千条，哪些边界计数能确定丢失发生在哪层？

## Sources

- [Linux 工业输入输出缓冲文档](https://docs.kernel.org/iio/iio_devbuf.html)：设备到用户空间缓冲接口实例。
- [Linux 直接内存访问指南](https://docs.kernel.org/core-api/dma-api-howto.html)：设备传输与内存映射概念。
- [Python 缓冲输入输出文档](https://docs.python.org/3.12/library/io.html)：用户态缓冲语义。

## Learning Connections

[Domain Overview](index.md) · [Previous: Monitoring Dashboard & Visualization](../03-monitoring-systems/05-monitoring-dashboard.md) · [Next: Device Communication & Protocols](02-device-communication.md)
