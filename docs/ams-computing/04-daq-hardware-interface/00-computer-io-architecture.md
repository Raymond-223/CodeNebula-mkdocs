---
title: Computer Architecture for I/O
---
# Computer Architecture for I/O

## Why a Device Cannot Use a Python Pointer

应用数组在内存里，设备也要读写内存，为何不能把数组地址发给设备？这个问题需要把 CPU、内存、地址空间和设备总线连起来。操作系统的虚拟内存可作为课程前置，本章只补它在设备 I/O 中的工程含义。先阅读此篇，再进入驱动与 DMA。

CPU 执行指令，寄存器保存当前计算状态，主存保存较大量数据。地址空间是一套“地址 → 访问对象”的解释规则，不是单独一块物理芯片。应用看到的是虚拟地址，处理器通过Memory Management Unit（MMU，内存管理单元） 和页表把它翻译到物理内存；不同进程中相同的虚拟地址可以对应不同物理页。地址数值相等不代表所指对象相同，虚拟连续也不保证物理连续。

## MMIO Before DMA

设备也有控制和状态寄存器，例如“启动传输”“完成标志”“缓冲区地址”。在 Memory-mapped I/O 中，某段地址被解释为设备寄存器访问，而不是 RAM。驱动先获得受管理的映射，再通过内核规定的访问函数读写，控制命令才能在正确顺序、字节序和屏障约束下到达设备。

普通内存读通常没有改变被读数据的副作用；设备寄存器读取却可能清除状态，写入也可能立即触发操作。因此“指针能解引用”不是充分的访问契约。用户态不能凭一个物理地址直接跨越内核保护，驱动要先验证调用权限、参数和缓冲区范围。`volatile` 主要约束编译器对访问的处理，不能独自解决总线写入完成、CPU 缓存或设备并发所有权。

## Polling, Interrupts & DMA

最简单的方法是轮询：CPU 不断读取状态，发现数据后搬运。它易理解，但空等与频繁搬运消耗 CPU。中断让设备在需要注意时通知 CPU，驱动读取完成状态并安排后续处理；中断不是“把所有数据直接传给应用”，仍需访问缓冲和确认设备状态。

Direct Memory Access（DMA，直接内存访问）让设备按驱动设置的DMA Descriptor（DMA描述符，即记录传输地址、容量和方向的任务条目）传输一块数据，不必CPU逐字节复制。驱动仍要准备合法地址，等待完成，处理错误，然后向用户态提供完整块。数据量大时，DMA降低搬运负担，但也引入新的共享内存协调责任；设备越快，错误交接越容易表现为间歇数据损坏。

![CPU 和设备的地址解释与缓冲所有权](../assets/diagrams/dma-ownership.svg)

## Three Addresses for One Buffer

教学假设：CPU 在某虚拟地址看到缓冲区，其物理页在另一地址，而 IOMMU 将设备使用的 DMA 地址映射到这些页。在常见4 KiB页映射教学示例中，CPU VA 0x7f00、PA 0x3f00、DMA 0x9f00都保留页内偏移0xf00；这里只展示一种可能映射，不是可访问的真实地址。三个地址都与同一数据区域有关，却来自不同地址空间。Input–Output Memory Management Unit（IOMMU，输入输出内存管理单元）是设备侧地址翻译与隔离机制；并非所有平台都有相同映射，也不能假定 DMA 地址永远等于物理地址。

应用还可能把页换出、重新分配或释放，驱动需要按 API 管理映射和缓冲生命周期。Python 的 `id()` 不是通用 DMA 地址接口，C++ 的 `vector.data()` 也只是用户态地址；把它们序列化交给设备不能替代映射、固定或缓冲注册。实际可行方式取决于驱动提供的受控接口。

## Follow Ownership Through One Transfer

设有两个固定容量块。初始 CPU 拥有空块，可以清理头部和提交描述符；提交并完成所需同步后交给设备，CPU 此时不再修改它。设备写完数据及完成信息并归还块；CPU 在完成所需同步后验证长度、序号和 CRC，再把有效记录交给解析层。处理结束后才能把块重新交给设备。

缓存一致性关心 CPU 缓存和设备可见内存是否相互一致。即使平台硬件一致，双方同时读写同一个逻辑记录仍可能竞态；内存一致性不能代替所有权协议。非一致或流式映射还需要按 DMA API 在访问阶段切换时同步，不能自己随意选择一个缓存刷新调用来凑流程。

这一过程可用 `CPU_OWNED → DEVICE_OWNED → COMPLETE → CPU_OWNED` 表示。错误例子是设备尚在写负载，CPU 只看到完成标志便在没有正确排序或同步的情况下读取：它可能拿到旧缓存或部分新数据。正确办法来自硬件手册、驱动子系统及 DMA API 契约，而不是在应用中加一次 `sleep`。

## Descriptors and Ordering Complete the Ownership Contract

DMA Descriptor（DMA描述符）是驱动提供给设备的传输任务记录，常含DMA地址、容量、方向、完成长度和所有权位。它指向数据块而不是数据内容；环形描述符表允许设备连续处理多个块，提交前要验证边界，完成后才允许复用。

缓存一致性回答各参与者是否最终看到同一存储位置的更新；内存访问排序回答先写负载、后写完成标志是否按协议被观察。即使硬件保持缓存一致，CPU/设备仍可能以不符合协议的顺序观察访问，需要DMA API、内存屏障及设备寄存器读写约定共同保证。CPU处理完成后重新提交描述符，闭环回到DEVICE_OWNED；不能只在首次映射时同步一次。

## Connections & Exercise

本章建立因果链：CPU 与设备处在不同访问路径 → 需要地址映射 → DMA 允许共享数据块 → 共享要求完成通知、同步和所有权 → 驱动提供用户态可用的稳定契约。下一篇 [Embedded Software & Device Drivers](03-embedded-software-drivers.md) 再将这些职责放到设备文件和读取路径中。

练习：解释“CPU 虚拟连续、设备 DMA 连续、物理连续”为何是三个不同断言；再画出缓冲区被用户态持有但设备已开始复用时的数据竞态。这里没有访问真实硬件或宣称验证目标平台缓存行为，所有示意只解释软件责任。

## Sources

- [Linux DMA mapping guide](https://docs.kernel.org/core-api/dma-api-howto.html)：虚拟、物理与 DMA 地址及映射责任。
- [Linux device I/O](https://docs.kernel.org/driver-api/device-io.html)：MMIO 访问与排序。

## Learning Connections

[Domain Overview](index.md) · [Previous: Device Communication & Protocols](02-device-communication.md) · [Next: Embedded Software & Device Drivers](03-embedded-software-drivers.md)
