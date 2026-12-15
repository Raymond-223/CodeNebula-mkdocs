---
title: Monitoring Architecture & Data Flow
---

# Monitoring Architecture & Data Flow

## Introduction

设备温度停止更新时，界面仍然显示绿色的旧值，这是比界面崩溃更隐蔽的监控失效。Monitoring System 持续采集观测、维护可解释的状态并向人员提供异常信息；显示一个数字只是最后一步。本章用教学模拟设备贯穿数据链，不代表 AMS 的内部架构。

## One Record Across the Monitoring Chapters

各阶段均使用[统一六字段记录](../02-scientific-data/01-scientific-data-models.md#one-telemetry-contract)：`{"device_id":"A","session_id":"s1","seq":7,"time_ms":1735689600000,"value":21.5,"quality":1}`。数值单位为Celsius；received_ms和单调到达时刻由接收方另记。session_id描述数据会话，connection_id描述本次网络连接，重连不会自动改变记录身份。

网络篇解帧、校验后返回Accepted ACK；并发篇交接同一字典；可靠性篇处理质量和新鲜度；Qt篇显示最新快照；SQL保存同一三元主键。它们是独立阶段实验，P2仍是待实施任务书。

## Layers & Contracts

Data Acquisition 将设备输出变成可接收数据，Data Collection 接收并标记来源，Data Processing 验证格式、单位和范围，State Management 维护每台设备的当前状态及新鲜度，Dashboard 呈现快照，Alarm System 根据规则维护告警状态，Logging 保存诊断事件。这些是职责边界，不要求每层都拆成独立服务。

![通用监控数据链与独立控制路径](../assets/diagrams/monitoring.svg)

数据流从设备向存储和界面传播；控制流从经过授权的操作入口向设备发送意图。二者可共享传输但不能共享模糊语义。成功显示新读数不意味着控制命令成功执行；命令需要唯一 ID、确认和审计，入门模拟项目只产生和展示遥测。

每条状态应包含数值、单位、设备和会话标识、源序号、事件时间、接收时间、质量标志。原始输入用于复查，最新状态用于快速显示，历史序列用于趋势分析，三者生命周期不同。模型的唯一主讲位置是 [科学数据格式与数据模型](../02-scientific-data/01-scientific-data-models.md)。

## Freshness & State Transitions

连接状态与数据状态必须分开保存。Connectivity采用UNKNOWN、CONNECTED、DISCONNECTED、RECONNECTING，由连接/握手/关闭事件推进。Freshness采用UNKNOWN、FRESH、STALE、INVALID：未收过有效数据时UNKNOWN，最新输入无效可标INVALID，有有效数据且年龄小于3秒为FRESH，达到3秒为STALE。连接断开可立即显示DISCONNECTED，旧数据仍可暂时FRESH；连接正常而停止测量则CONNECTED+STALE。

| 事件或条件 | 连接状态转移 | 数据状态处理 |
|---|---|---|
| 启动 | UNKNOWN | UNKNOWN |
| 连接并完成握手 | CONNECTED | 保持原有效数据年龄 |
| 收到quality=1且验证通过的记录 | 不由此猜测新连接 | 更新last_valid及数值，FRESH |
| 收到坏数据/quality=0 | 不改变连接状态 | INVALID，last_valid不刷新 |
| 有效数据年龄达到3秒 | 不改变连接状态 | STALE（或继续展示INVALID及旧数据年龄） |
| 检测到EOF/复位 | DISCONNECTED | 保留最后有效值和年龄 |
| 开始退避重连 | RECONNECTING | 年龄持续增加 |

本机单调时钟记录有效接收t_v，年龄a=t-t_v。5秒可作为应用健康告警阈值，不能据此断言网络连接已断开；若每0.5秒检测，忽略调度时阈值后的检测延迟为0至0.5秒。Heartbeat（心跳）是按约定周期传递的存活信息，不等同新测量；持续心跳不能刷新业务数据年龄。

![连接和业务新鲜度是两个状态轴](../assets/diagrams/monitoring-states.svg)

## Latency & Reliability Budgets

端到端延迟是采集、传输、排队、处理和显示等待之和：$L=\sum_i L_i$。这个分解要求各段测量口径一致；跨机器时钟未同步时不能随意相减时间戳。模拟目标若为 500 ms，可分配 100 ms 给传输与接收、100 ms 给排队与处理、200 ms 给刷新、100 ms 给余量。p95/p99分别是95%/99%的观测延迟不超过的分位点，须明确采样窗口与估计方法。需要测量整体 p95/p99，不能把各段 p99 简单相加当成整体 p99。

可靠性不只是进程活着，还包括数据是否有效、新鲜、完整。持久化故障时可暂时保持实时显示，但必须显示“历史存储不可用”，并约束临时缓存容量。采集链异常不能被界面层吞掉，见 [可观测性与系统可靠性](04-observability-reliability.md)。

## Worked Design & Self-check

从一台每秒发一条模拟温度的设备开始：接收线程只解帧并排入有界队列，处理线程验证并更新状态，界面定时读取快照，记录线程保存必要历史。每个边界明确输入、输出、错误和容量。若界面暂停五秒，采集是否继续？若队列满了，旧数据是阻塞、落盘还是丢弃？这些决策由 [并发与实时数据处理](03-concurrency-real-time-processing.md) 落地。

## Sources

- [OpenTelemetry 可观测性信号文档](https://opentelemetry.io/docs/concepts/signals/)：日志、指标与链路信息的分工。
- [Python 单调时钟文档](https://docs.python.org/3.12/library/time.html#time.monotonic)：本机时间间隔测量。
- [Qt 线程概念文档](https://doc.qt.io/qt-6/threads-qobject.html)：界面与后台任务边界。

## Learning Connections

[Domain Overview](index.md) · [Previous: Large-scale Data Processing & Visualization](../02-scientific-data/05-large-scale-data-processing.md) · [Next: Networking & Communication](02-networking-communication.md)
