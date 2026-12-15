---
title: Embedded Software & Device Drivers
---

# Embedded Software & Device Drivers

## Introduction

用户程序调用 `read`，硬件却通过中断和 DMA 提交数据。理解中间边界才能判断错误应在应用、驱动还是固件中修复。Embedded System 是围绕特定任务组织的计算系统；Microcontroller Unit（MCU）常集成 CPU、内存和外设，Firmware 是其运行的软件。它们不必使用 Linux。

## Read the Driver Boundary After the I/O Prerequisite

先读 [Computer Architecture for I/O](00-computer-io-architecture.md) 再回到本篇。应用、驱动和固件分别拥有不同职责：应用解释记录及业务错误；驱动管理设备资源、缓冲映射和内核接口；固件按设备协议产生或消费数据。把坏CRC问题一律交给驱动、把 DMA 地址问题留给 Python 猜测，都会把错误放到缺乏足够信息的层。

跟踪一个接收块：驱动建立合法 DMA 映射并把缓冲交给设备；设备完成后通过状态与中断通知；驱动按 API 同步并确认有效长度；应用获得可读片段后累计到完整帧；解析通过后才提交业务记录。应用暂时持有缓冲的零拷贝视图时，驱动不能立即把同一块重新交给设备写入。所谓零拷贝省掉的是复制，不是所有权或生命周期管理。

设备拔出时，等待必须被唤醒并返回可识别错误，已映射视图要按接口失效或保留策略处理。工程测试应覆盖读取中断、短读、设备重启及退出，而不只验证第一次读取成功。真实寄存器与DMA访问需要目标文档和硬件，本知识库不通过直接访问未知地址来“验证”。

## User Space & Kernel Space

Linux 应用位于 User Space，通过系统调用进入 Kernel Space。Device Driver 管理硬件资源、并发访问和内核接口，向用户提供文件操作、网络接口或专门子系统 API。`/dev` 节点是入口而非数据文件副本，权限控制决定谁能打开设备。设备名可能变化，应根据设备身份和 udev 规则建立稳定映射。

典型应用流程是打开、配置、等待就绪、循环读取、解析、关闭。一次 `read` 可能只返回部分请求字节，非阻塞读取可返回暂时不可用；错误码与零长度的含义需按设备接口约定解释。不要把“没有立即读到”直接当成设备永久损坏。`poll`/`select` 可等待多个可轮询描述符，但具体驱动是否支持需要文档确认。

## Readiness, Configuration and Stable Device Names

poll/select等待描述符可读、可写或异常，返回可读只表示某种读操作可推进，不承诺完整应用帧已到齐。ioctl是设备相关控制系统调用，可设置参数或查询状态，参数结构和权限由驱动定义。udev根据内核设备事件及规则管理节点、权限和稳定符号链接，不能只凭易变的tty编号识别设备。termios的终端配置与应用协议解析仍是两个层次。

## Registers, MMIO & Interrupts

Register 是设备公开的控制或状态单元，可能具有读取清除、写 1 清除或保留位等语义；不能像普通变量一样随意读改写。Memory-mapped I/O（MMIO）把设备访问映射到地址空间，但缓存、排序和副作用与 RAM 不同。内核应使用适合架构的映射和读写接口，不可把普通 `memcpy` 或 `volatile` 当成通用解决方案。

Interrupt 通知 CPU 有事件需要处理。中断处理路径通常应短小，把耗时操作推迟到允许的上下文，不能在禁止睡眠的上下文里执行阻塞任务。高频逐条中断可能产生显著开销，因此设备可按批次通知；批次越大通常吞吐越高、等待越长。

## DMA & Ownership

Direct Memory Access（DMA）让设备在驱动设置后传输数据块，减少 CPU 逐字节搬运。CPU 虚拟地址、物理地址和设备使用的 DMA/总线地址可能不同，不能把用户指针原样交给设备。驱动通过 DMA API 获取合适映射，还要遵守缓存一致性和所有权切换规则。

用环形缓冲举例：驱动提供空闲块，设备填充后提交完成描述，CPU 只处理已经归还的块；处理完才把块交还设备。若设备仍在写而应用已读，就可能出现半新半旧记录。吞吐足够也不能弥补错误的所有权协议。此处只解释机制，真实驱动必须依据目标内核版本、硬件手册和子系统要求实现。

## Worked Example

以下只在 Linux 上运行，用系统提供的 `/dev/zero` 演示设备文件句柄的获取、短路径读取和自动关闭，不接触未知硬件，也不冒充设备驱动。

```python
import os
fd = os.open("/dev/zero", os.O_RDONLY)
try:
    data = os.read(fd, 16)
    assert data == bytes(16)
    print(len(data))
finally:
    os.close(fd)
```

输出 `16`。真实串口要额外配置 termios，SPI/I²C 等有各自接口，不能把这个例子直接替换路径后就宣称支持任意设备。

## Accumulate Short Reads and Advance Ring Positions

下面模拟read最多返回请求字节的一部分。第一次请求4仅得AB，第二次得C，第三次才得DEF；应用累计六字节后再提交记录。EOF不代表残留内容完整。

```python
from collections import deque
pieces = deque([b"AB",b"C",b"DEF",b""])
def read_device(maximum):
    piece = pieces.popleft()
    assert len(piece) <= maximum
    return piece
pending, records = bytearray(), []
while True:
    chunk = read_device(4)
    if not chunk: break
    pending.extend(chunk)
    while len(pending) >= 6:
        records.append(bytes(pending[:6])); del pending[:6]
assert records == [b"ABCDEF"] and not pending
```

环形缓冲容量C时，用单调逻辑读写位置r、w表示状态，驻留量w-r必须在[0,C]。实际数组索引是位置mod C。例如C=4，初始r=w=0，写3项后w=3；读2项后r=2；再写3项后w=6，依次写索引3、0、1，当前w-r=4已满，不能覆盖未读项。只保存取模下标会让满和空都看似r==w，需要保留计数/额外一位或牺牲一个槽。并发读写仍需同步与所有权，取模算术不会自动线程安全。

## Engineering Applications & Self-check

排查采集停顿时，依次核对设备身份、权限、驱动绑定、内核日志、读取错误和应用队列。日志应记录设备错误而非反复重试到 CPU 满载。队列与处理层接回 [数据采集系统](01-data-acquisition-systems.md)，资源生命周期接回 [科研软件中的现代 C++](../01-foundations/02-modern-cpp.md)。自查：为什么 `volatile` 不能代替 DMA 同步？因为编译器访问约束不能完整规定设备与 CPU 的缓存和所有权交接。

## Sources

- [Linux 设备输入输出文档](https://docs.kernel.org/driver-api/device-io.html)：MMIO 访问与排序。
- [Linux 直接内存访问指南](https://docs.kernel.org/core-api/dma-api-howto.html)：地址和映射生命周期。
- [Linux read 系统调用手册](https://man7.org/linux/man-pages/man2/read.2.html)：读取返回值和错误。

## Learning Connections

[Domain Overview](index.md) · [Previous: Computer Architecture for I/O](00-computer-io-architecture.md) · [Next: FPGA Fundamentals for Software Engineers](04-fpga-fundamentals.md)
