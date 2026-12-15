---
title: Practical Projects
---

# Practical Projects

## Scope

这里是三份后续实施任务书，本阶段只完成任务、原理、步骤与验收标准。使用模拟数据和环回网络，不依赖 AMS 内部资料或购买硬件。尚未运行项目，因而不提供虚构截图或测试通过记录。

1. [P1——科学数据分析工具](p1-scientific-data-analysis.md)：把数据模型、数组和统计串成离线流水线。
2. [P2——实时监控系统](p2-real-time-monitoring.md)：把网络、并发、状态、告警和界面串起来。
3. [P3——数据采集与设备通信模拟器](p3-daq-device-communication.md)：验证二进制协议、增量解析及丢失对账。

## Shared Delivery Contract

每个项目独立目录，至少包含 README、src、tests、data/simulated、config 和 outputs。提交固定随机种子、输入清单、完整命令、预期结果及真实测试记录。截图只能在实现后由实际运行生成，测试结果必须包含环境、日期和失败记录。

共同参考 [可复现科学计算](../05-research-engineering/01-reproducible-computing.md) 与 [数据完整性与工程安全](../05-research-engineering/03-data-integrity-security.md)。任务阈值都是可调整的教学验收参数，不能移作生产承诺。
