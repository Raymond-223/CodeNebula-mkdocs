---
title: Observability & System Reliability
---

# Observability & System Reliability

## Introduction

“进程还在”不能解释“数据为什么没来”。Observability 是从系统输出推断内部状态的能力，Reliability 则关注在给定条件和时间内是否履行服务。本章将发现、定位与恢复连成闭环，所有阈值都是教学配置。

## Logs, Metrics & Health

Logging 保存离散事件，应包含 UTC 时间、级别、模块、设备、会话及请求 ID；堆栈只在异常边界保留，避免每条数据都刷屏。Metrics 用有界标签的时间序列汇总数量和分布，例如接收总数、坏帧数、队列长度、数据年龄、处理延迟。不要把每个序号都当标签，否则基数无限增长。Trace 可串联一次请求的跨模块耗时，但单机入门可先使用相关 ID。

Health Check 应区分存活、可服务和业务数据新鲜度。存活检查回答事件循环是否推进，服务检查回答依赖和存储是否可用，业务检查回答是否持续收到有效记录。Watchdog 由另一执行单元检查进展并按策略重启，心跳必须由实际工作路径更新；单独一个“我还活着”线程可能掩盖主线程卡死。

## Alarm State & Hysteresis

告警是有生命周期的状态，不是一次 `print`。温度超过 30 持续三个样本触发，低于 28 持续三个样本恢复，可以降低边界抖动；这称为滞回（Hysteresis）。阈值、持续时间、严重级别、确认和恢复应分别记录。人工确认不等于故障恢复，设备离线不能简单等同于数值正常。

```python
values = [29, 31, 32, 33, 29, 27, 27, 27]
active, high, low = False, 0, 0
for x in values:
    high = high + 1 if x > 30 else 0
    low = low + 1 if x < 28 else 0
    if not active and high >= 3:
        active = True; print("TRIGGER", x)
    elif active and low >= 3:
        active = False; print("RECOVER", x)
```

输出 `TRIGGER 33` 和 `RECOVER 27`。按样本数持续的规则在采样频率变化时会改变时间含义；真实系统常需单调时长和最大样本间隔约束。告警判断应在原始有效数据处理路径执行，独立于 GUI 刷新。

## Failure Scenarios & Recovery

| 故障 | 诊断证据 | 恢复策略与边界 |
|---|---|---|
| 网络断开 | 连接异常、重连次数增、业务年龄增 | 有限退避重连，清空旧连接半帧，新建connection_id，保留session_id与重传主键 |
| 设备停止采样 | 连接活着但有效序号不前进 | 保留CONNECTED并标STALE，不把旧值画成新值 |
| 异常数据 | 解析拒绝、范围错误、CRC 失败 | 隔离坏帧并计数，不刷新有效数据时间 |
| 存储失败 | 写错误和磁盘剩余量异常 | 显式降级，缓存设上限，恢复后校验落盘 |
| 进程崩溃 | 外部监督器退出码、最后进度 | 保存证据后有限重启，避免崩溃循环 |

Retry 要有限次数或总截止时间，并加入退避。对无副作用读取通常容易重试，对状态修改则要幂等键或结果查询。Graceful Degradation 意味着明确减少服务，例如停止历史查询但保留最新状态；不能静默丢数据后继续显示“全部正常”。

## Apply Freshness and Alarm Rules to the Shared Record

```python
def freshness(now, last_valid, latest_quality):
    if latest_quality == 0: return "INVALID"
    if last_valid is None: return "UNKNOWN"
    return "STALE" if now-last_valid >= 3 else "FRESH"
connectivity = "CONNECTED"
assert freshness(1.2,1.,1) == "FRESH"
assert freshness(4.2,1.,1) == "STALE" and connectivity == "CONNECTED"
assert freshness(1.2,None,None) == "UNKNOWN"
assert freshness(1.2,1.,0) == "INVALID"
connectivity = "DISCONNECTED"  # EOF立即改变连接状态。
assert freshness(1.5,1.,1) == "FRESH"
```

本例只计算数据状态，连接状态由Socket事件推进。INVALID可以同时显示上一次有效值及其年龄，但不得用坏数据刷新last_valid。实际告警采用前节持续3样本和滞回，判断在业务路径执行。

一条实际结构化日志可为 `{"time":"2026-12-15T06:00:00Z","level":"WARNING","event":"connection_closed","device_id":"A","session_id":"s1","connection_id":"c2","buffer_discarded_bytes":10}`。序号和连接ID适合日志相关字段，不作无限增长的指标标签。Counter只累计事件总数（进程重启可能归零），Gauge表示可升降的当前量如队列长度，Histogram按桶累计延迟分布用于估计p95/p99。Trace（链路跟踪）关联一次请求在多个模块的跨度及耗时，Watchdog（看门狗）检查实际工作进展。

重连案例：A/s1/7保存后确认丢失，c1关闭；c2握手仍是A/s1，重发7由主键识别为重复，发送方继续8。只有设备重新启动或序号空间重新开始，才使用新的session_id。

## Configuration & Reliability Measures

配置与代码同样需要模式、范围和版本验证，启动时打印脱敏后的有效配置。阈值更改应留审计轨迹，并能回滚到上一个已知有效配置。凭证应从受控环境或秘密管理系统加载，日志不能包含令牌。

可修复系统在稳定更新周期模型下，可用性可近似为 $A=U/(U+D)$，其中 $U$ 是平均正常时间，$D$ 是平均停机时间。例如平均运行 999 h、修复 1 h，$A=99.9\%$。这个长期平均不能保证任意一次停机短于 1 h，也不能证明数据正确。另设恢复时间目标和可容忍数据丢失窗口，并通过演练验证。

## Engineering Applications & Self-check

模拟一次断网：先确认报警出现，再定位接收停顿、确认重连退避、恢复后验证旧状态未覆盖新状态、检查丢失范围是否报告。故障恢复也需要测试结果，而非“重启后看起来正常”。实现目标见 [P2——实时监控系统](../projects/p2-real-time-monitoring.md)，备份恢复见 [数据完整性与工程安全](../05-research-engineering/03-data-integrity-security.md)。

## Sources

- [Google 站点可靠性工程监控指南](https://sre.google/sre-book/monitoring-distributed-systems/)：症状、原因和告警设计。
- [OpenTelemetry 可观测性信号文档](https://opentelemetry.io/docs/concepts/signals/)：可观测性信号。
- [Python 日志文档](https://docs.python.org/3.12/library/logging.html)：日志接口及级别。

## Learning Connections

[Domain Overview](index.md) · [Previous: Concurrency & Real-time Data Processing](03-concurrency-real-time-processing.md) · [Next: Monitoring Dashboard & Visualization](05-monitoring-dashboard.md)
