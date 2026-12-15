---
title: FPGA Fundamentals for Software Engineers
---

# FPGA Fundamentals for Software Engineers

## Introduction

上位机看到 FPGA 输出数据，不代表 FPGA 像 CPU 一样逐行运行程序。Field-Programmable Gate Array（FPGA）通过配置逻辑和互连实现硬件数据路径。本章只建立接口协作所需的时钟、状态和吞吐概念，不要求设计复杂数字电路。

## Hardware Description & Execution

CPU 按指令流操作寄存器和内存，FPGA 可实现多个并行数据通路。Hardware Description Language（HDL）如 Verilog 描述硬件结构与行为，综合工具将可综合部分映射为逻辑，再布局布线。Bitstream 是配置产物，不是普通 CPU 可执行文件，通常还与器件、工具版本及约束有关。

Combinational Logic 的输出依赖当前输入，Sequential Logic 的状态随时钟边沿更新。Register 保存状态，Clock 给出同步更新基准。下面 Python 程序仅模拟一个 4 位同步计数器的数学状态转移，不是 HDL，也不验证器件时序。

```python
counter = 0
for cycle in range(6):
    reset = cycle == 0
    enable = cycle != 3
    counter = 0 if reset else ((counter + 1) & 15 if enable else counter)
    print(cycle, counter)
```

状态依次是 `0,1,2,2,3,4`。它表达 $q_{k+1}=0$（复位）或 $(q_k+1)\bmod16$（使能）或 $q_k$（保持）。HDL 的时序赋值通常按旧状态同时计算下一状态，与 Python 顺序赋值不同；阅读 Verilog 时应先找时钟、复位和寄存器边界，再看表达式。

## Registers, Flip-flops & Clock Edges

触发器（Flip-flop）可理解为在指定时钟边沿采入一个比特、并在边沿之间保持的存储单元；多个触发器构成寄存器。组合逻辑不等待边沿，会随输入传播而改变输出，但传播不是瞬时的。时钟域是由同一时钟关系约束的一组逻辑，不能把“所有模块都运行”理解成它们总在同一边沿交换数据。

建立时间（Setup Time）要求输入在采样边沿之前稳定足够久，保持时间（Hold Time）要求边沿之后继续稳定一小段时间。前者防止新数据来得太晚，后者防止数据变化得太早。正文的 $t_{cq}+t_{logic}+t_{setup}+t_{margin}\le T$ 只描述简化的建立时间预算，不是完整签核公式；保持检查依赖最短路径、时钟偏斜与库约束，降低频率也不自动消除所有保持违例。

![时钟边沿、采样稳定区与流水线](../assets/diagrams/fpga-timing.svg)

以两级流水线举例：边沿0将A锁存到第一级，边沿1第二级兼输出寄存器得到A，同时第一级接收B，边沿2输出B。在没有停顿时，每拍能接收一个新输入，但A从边沿0锁存到边沿1输出仍经过一个级间时钟间隔，另计t_cq。吞吐和延迟因此可以独立变化；上位机还要把接口等待和帧传输计入端到端延迟。

## Read a Real Synchronous Counter

下面是Verilog-2005同步计数器，可综合部分没有Python循环或软件sleep。示例与 `examples/verilog/counter.v` 完全一致，配套testbench在同目录。它描述4个状态位随时钟上升沿更新，不把源代码逐行翻译成CPU指令。

```verilog
module counter (
    input wire clk, input wire reset, input wire enable,
    output reg [3:0] count
);
always @(posedge clk) begin
    if (reset)
        count <= 4'd0;
    else if (enable)
        count <= count + 4'd1;
end
endmodule
```

`module` 定义端口边界，`wire` 连接信号，`reg [3:0]` 在这种传统Verilog语法中表示可在过程块赋值的4位变量，是否形成触发器由时序写法决定。`always @(posedge clk)` 指每个上升沿执行状态更新；`reset`为同步高有效复位，只有采样边沿才使count归零，并不在任意复位变化时立即更新。

`<=` 是非阻塞赋值：先按当前采样时刻的旧状态计算右侧，再在仿真时间步相应更新阶段提交。多个寄存器因而可以表达同时更新，而不是像Python赋值一样后句立刻看到前句的新值。enable为0时没有赋新值，寄存器保持；4位加法自然模16回绕。不要在这个时钟块中用阻塞赋值偷偷改变跨寄存器的状态关系。

使用Icarus Verilog可执行 `iverilog -g2005 -s tb -o simulation counter.v tb.v`，再运行 `vvp simulation`。测试在下降沿改变控制信号，在上升沿之后等待一个仿真时间单位检查结果，避免与非阻塞更新产生测试竞态；覆盖复位、三次递增、保持和回绕。`#5`与`#1`出现在测试台中用于仿真，不是要求综合工具在芯片里生成软件延时。

图中的Data必须围绕采样上升沿稳定，Output则经过时钟到输出延迟后更新。RTL仿真只验证逻辑行为；建立/保持时间和真实传播延迟需要目标器件、约束及实现后时序分析。仿真通过不能证明硬件时序已收敛。参考 [Icarus Verilog使用说明](https://steveicarus.github.io/iverilog/usage/)。

## FSM & Timing

Finite State Machine（FSM）把控制分为状态、输入和转移，例如 `IDLE → RECEIVE → CHECK → SEND`；错误可转向恢复状态。每个状态要说明是否消耗输入、是否产生输出、超时由哪个时钟域计数。软件与 FPGA 协作时，共同认可的协议状态机比变量命名更关键。

![帧解析的状态推进与错误恢复](../assets/diagrams/frame-state.svg)

同步路径的简化时序条件为 $t_{cq}+t_{logic}+t_{setup}+t_{margin}\le T$，其中 $t_{cq}$ 是寄存器输出延迟、$t_{logic}$ 是组合路径延迟、$t_{setup}$ 是下一级建立时间、$t_{margin}$ 是偏斜等余量，$T$ 是时钟周期。若总和为 8 ns，则这个简化条件要求周期不小于 8 ns，即频率不高于约 125 MHz；真实约束还涉及保持时间、跨时钟域和布局布线报告，不能只用此式签署设计。

流水线把组合路径拆为多级，可增加延迟而提高稳态吞吐。例如每周期接受一个输入、四级流水线、100 MHz，在没有停顿时理想吞吐为 $10^8$ 个/s，统一按“边沿0已锁存第一级”计时，边沿1进入第二级、边沿2第三、边沿3第四级兼输出，所以输入锁存到输出更新相隔3T=30ns，另计最后一级t_cq。若从边沿0之前一个周期的输入计算开始计时，可定义4T=40ns，但本篇不采用该起点。实际 I/O 和握手通常会降低有效吞吐。

## Follow Two Pipeline Stages by Clock Cycle

以下是两个计算级、输出在第二级寄存器中的约定：边沿0接收A到第一级，边沿1第二级得到A同时第一级得到B，边沿2第二级得到B。若接口把第二级之后再加独立输出寄存器，才会多等一拍，必须先说清楚寄存器边界再数延迟。

| 时钟边沿之后 | 第一级寄存器 | 第二级／输出寄存器 | 本拍接受输入 |
|---|---|---|---|
| 复位 | 空 | 空 | 无 |
| 0 | A | 空 | A |
| 1 | B | A | B |
| 2 | C | B | C |
| 3 | D | C | D |

表中空表示有效位为0，不意味着数据寄存器必须为0。本表与配图均采用第二级兼输出的约定；若另加输出寄存器则首结果晚一拍，阅读接口时应确认采用哪一种；稳态仍可能每拍接受一个输入。若下游未ready，是否保持全部级、逐级回压或丢弃，必须由协议定义。

## Simultaneous Registers and Valid/Ready

下面是可运行仿真的两级寄存器模块，配套two_stage_tb.v实际验证：复位后边沿0采A=7，s1=7、s2=0；边沿1采B=8，s1=8、s2=7。两个非阻塞赋值都读取边沿之前的状态，若把第二句误当成顺序赋值就会错误认为边沿0输出7。

```verilog
module two_stage(input wire clk, input wire reset,
                 input wire [7:0] data, output reg [7:0] s1, s2);
always @(posedge clk) begin
    if (reset) begin s1 <= 0; s2 <= 0; end
    else begin s1 <= data; s2 <= s1; end
end
endmodule
```

Valid/Ready是一个边沿握手：仅在采样边沿valid=1且ready=1时转移一条数据；valid=1、ready=0时，来源必须保持数据和valid直到被接受。接收方不能仅看到valid就重复消费，来源也不能在未握手时换掉负载。若在每级加入此接口，要明确停顿如何向上游传播，不能继续套用无停顿的固定延迟表。

## Clock Domain Crossing Without Guesswork

Clock Domain Crossing（CDC，跨时钟域）是信号从一个时钟域进入另一个域。异步输入可能在采样边沿附近变化，使触发器暂时无法立即稳定为0或1，称为亚稳态。对单比特电平，经过审核的多级同步器可降低失败概率，但不能宣称绝对消除；短脉冲还可能完全没被慢时钟采到，需要脉冲扩展或握手等协议。

多个比特分别同步，不能保证它们来自同一个字。Asynchronous FIFO（异步先进先出队列）提供跨两个时钟域的有序数据交接，典型设计用独立读写指针及受控的跨域同步管理满空状态。这里不要求从零实现，软件工程师要确认吞吐、满空语义、复位和接口版本；不能用“再等几微秒”替代 CDC 设计。协议状态机和黄金测试样本是与固件团队共同验收的接口证据。

## Cross Two Clock Domains Through an Explicit Interface

```text
Clock A (100 MHz)                      Clock B (80 MHz)
producer -- write/ready --> [ asynchronous FIFO ] -- read/valid --> consumer
             write pointer -- synchronizer --> read-side status
             write-side status <-- synchronizer -- read pointer
```

图中两端各按自己的时钟读写；指针状态经专门CDC机制同步，数据通过FIFO协议交接，不是对整条多位数据逐位打两拍。同步延迟会影响满空判断的及时性，复位须协调两侧；这张示意解释责任，不提供可直接综合的异步FIFO实现。

## Host Interface & Limitations

上位机应得到接口版本、字节序、寄存器语义、帧长、序号、复位行为及错误计数。有效/就绪握手只有双方同时允许时才转移数据；停止接收需要通过缓冲和回压传播，不能依赖上位机“足够快”。跨时钟域不能简单直连多位数据，需要经审核的同步或异步 FIFO 设计，这里只学习风险和接口，不展开电路实现。

固件升级后重新核对协议与软件兼容性，并保留可回退配置及模拟黄金输入。实践边界见 [P3——数据采集与设备通信模拟器](../projects/p3-daq-device-communication.md)，数据通路见 [数据采集系统](01-data-acquisition-systems.md)。自查：为什么一个结果延迟增加的流水线仍可能更快处理大量输入？因为延迟和稳态吞吐是不同指标。

## Sources

- [AMD Vivado 综合指南 UG901](https://docs.amd.com/r/en-US/ug901-vivado-synthesis)：可综合 HDL 与寄存器推断，版本按目标工程确认。
- [AMD 时序分析指南 UG906](https://docs.amd.com/r/en-US/ug906-vivado-design-analysis)：时序分析与报告。
- [Intel FPGA 设计建议](https://www.intel.com/content/www/us/en/docs/programmable/683082/current/introduction.html)：同步设计及流水线原则。

## Learning Connections

[Domain Overview](index.md) · [Previous: Embedded Software & Device Drivers](03-embedded-software-drivers.md) · [Next: Reproducible Scientific Computing](../05-research-engineering/01-reproducible-computing.md)
