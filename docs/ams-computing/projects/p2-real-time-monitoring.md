---
title: P2 — Real-time Monitoring System
---

# P2 — Real-time Monitoring System

## Problem & Prerequisites

目标是监控多台模拟设备，即使出现半帧、断网、坏数据或慢界面，也能给出可信状态。先完成 [监控系统——实时软件系统](../03-monitoring-systems/index.md)。建议 Python 3.12 + PyQt6 6.x，环回 TCP 和 JSON Lines；也可使用其他 GUI，但必须保持线程和状态契约。

## Target Architecture

![模拟监控分层](../assets/diagrams/monitoring.svg)

Device Simulator 持续生成数据并实现重连；TCP Server 接收连接，Data Parser 维护各连接独立的有界缓冲，Processing Engine 从线程安全队列验证输入，State Manager 原子提交快照，Alarm System 判断所有有效数据，Dashboard 定时刷新，Logging 保存结构化事件。前置还包括 [Data Storage & SQL Basics](../01-foundations/05-data-storage-sql.md)。SQLite 是无需单独服务进程的嵌入式关系数据库；历史可用 SQLite 或有上限内存缓冲加文件存储，记录选择依据。

每个设备流包含 `device_id/session_id/seq/time_ms/value/quality`，采用[统一契约](../02-scientific-data/01-scientific-data-models.md#one-telemetry-contract)，长度限制 4096 字节。学习配置：每台 10 Hz，界面 5 Hz，队列容量 200 条，三秒无有效数据标STALE，五秒触发数据健康告警；连接状态独立维护；这些配置必须可修改并写入运行记录。无效数据不刷新有效时间，重连只新建connection_id并清空旧连接半帧，保留session_id及重传主键；设备重启/序号重置才更换session_id。

## Implementation Stages

1. 先完成命令行版模拟器和接收端，支持分片、合并、坏 JSON、离线开关和固定种子；每个连接有关闭及重连日志。
2. 接入有界队列和处理线程，明确满队列策略。完整历史选择回压或有界落盘，界面快照允许覆盖旧值，所有策略丢弃都计数。
3. 实现状态机、单调时钟新鲜度及每设备会话序号检查，分别维护Connectivity和Data Freshness，不用单个年龄猜测网络状态。
4. 实现阈值滞回告警、确认和恢复状态；UI 刷新频率不得影响业务判断。
5. 接入 Qt 主线程界面，显示状态、年龄、实时曲线、历史区间和告警；Worker 只传快照，不直接修改控件。
6. 实现关闭流程：停止模拟输入、唤醒接收、关闭队列、等待处理、保存状态和日志，再结束界面。消费者错误必须传回管理线程。

## Fault Injection & Acceptance

| 场景 | 操作 | 教学验收标准 |
|---|---|---|
| 断连重连 | 模拟器关闭网络 8 s 后恢复 | 检测EOF立即DISCONNECTED并有限退避；数据年龄独立进入STALE；恢复连接保持原数据会话，重传去重 |
| 分片与多帧 | 按每个字节边界拆分、连续拼接帧 | 内容与整帧输入一致，无重复业务提交 |
| 异常输入 | 坏JSON、缺字段、NaN/Infinity、1e400、重复键、bool序号、超长帧 | 拒绝并分类计数，缓冲有界，不杀死整个服务 |
| 慢处理 | 消费速度降为输入一半 | 队列不超过容量，回压/丢弃指标可解释 |
| 慢界面 | 暂停绘图 5 s | 采集及告警持续推进，恢复不回放全部旧刷新 |
| 告警尖峰 | 在两次 UI 刷新间注入越限样本 | 业务告警可检出，按持续条件决定触发 |
| 历史与掉线 | 查询包含离线区间 | 缺口可见，旧值没有被标为新测量 |
| 优雅退出 | 活跃传输时关闭窗口 | 在设定的 5 s 教学截止内退出，无遗留线程及半份最终文件 |

## Identity, ACK and State Acceptance

同一A/s1/7在新连接重传，只能保存一次；设备新启动A/s2/0可以合法保存。seq到4294967295后先切换新session_id，再发送0，不允许同一会话回绕。Accepted ACK只代表验证，Persisted ACK必须来自约定持久化成功路径；测试应模拟提交前失败和提交后确认丢失。

同时验收CONNECTED+STALE（设备停止采样）、CONNECTED+INVALID（持续坏数据）、DISCONNECTED+FRESH（刚断连旧数据仍新鲜）及UNKNOWN+UNKNOWN。慢GUI恢复不得回放全部逐样本通知，须报告快照覆盖数与历史/告警处理数，不能混为数据丢失。

## Evidence & Deliverables

实现后提交实际运行截图：全设备状态、离线状态、告警历史；测试记录包含环境、配置、种子、日期、预期、实际、耗时及失败证据。性能报告记录吞吐、队列峰值和端到端延迟口径，不能只写“流畅”。

本阶段仅完成任务书，没有完整系统、截图或项目测试结果。正文 [网络与通信](../03-monitoring-systems/02-networking-communication.md) 的最小 Client/Server 可先运行以理解机制，不能算作项目已实现。
