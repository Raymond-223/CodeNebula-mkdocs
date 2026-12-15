---
title: P3 — DAQ & Device Communication Simulator
---

# P3 — DAQ & Device Communication Simulator

## Problem & Prerequisites

目标是接收可能被拆分、损坏、丢失或重复的数据帧，并解释哪些记录成功持久化。先完成 [数据采集与硬件接口——设备集成](../04-daq-hardware-interface/index.md) 和 [网络与通信](../03-monitoring-systems/02-networking-communication.md)。第一版建议 Python 标准库 + Socket，后续可迁移 C++，无需实际串口或硬件。

## Protocol & Architecture

![模拟 DAQ 流程](../assets/diagrams/daq.svg)

采用 [设备通信与协议](../04-daq-hardware-interface/02-device-communication.md) 的 23 字节 v1 帧，避免第二份协议说明产生冲突：Big-endian、固定头、4 字节负载、32 位序号、64 位 UTC 毫秒和完整 CRC 参数。连接握手携带device_id和session_id，映射到[统一模型](../02-scientific-data/01-scientific-data-models.md#one-telemetry-contract)；重连清半帧并更换connection_id，保持数据会话及重传主键。第一版只做遥测，不包含设备控制。

模块划分：模拟源 → 帧编码 → 故障注入 → Socket → 增量解析 → 校验及序号跟踪 → 原始/结构化持久化 → 对账报告。注入器保存真值清单，接收器独立运行，才能比较发送、拒绝、接受和保存的数量。

## Implementation Stages

1. 先固定协议与黄金十六进制样本，验证标准 CRC 检查串，不依赖自发自收作为唯一正确性证明。
2. 先运行设备通信正文的完整解析器及故障测试，再编写纯函数编码器和有界增量解析器；每个输入调用可输出零条或多条记录，并保留剩余半帧。
3. 加入逐字节分片、任意合并、噪声、错误长度和 CRC 翻转；每次解析循环要消耗数据或等待，防止空转。
4. 接入模拟发送端与环回 Socket，使用可控速率和固定种子生成记录。定义超时与断开清理策略。
5. 在会话内跟踪连续序号、重复及乱序窗口；模序号比较与设备重启分别解释；本项目同一数据会话禁止回绕，到上限后先轮换session_id。无法判定的缺口标为未决，不立刻冒称确定丢包。
6. 原始字节与结构化有效记录分区保存，输出拒绝原因、缺口范围、重复数、速率、队列峰值和持久化总数。

## Acceptance Matrix

| 测试 | 输入 | 预期 |
|---|---|---|
| 黄金 CRC | ASCII `123456789` | `0x29B1` |
| 完整帧 | 固定序号、时间及 21.5 | 23 字节；解码字段准确 |
| 所有拆分点 | 23 字节帧按 1…22 拆分 | 每种输入恰好输出一条相同记录 |
| 合并帧 | 连续三帧一次输入 | 顺序输出三条，余缓冲为空 |
| 错误数据 | 翻转负载一位，后跟合法帧 | CRC 错误可见，后续帧可恢复 |
| 伪长度 | 声称负载 65535 | 立即拒绝，缓冲不随伪长度无限增长 |
| 序号缺口 | 1、2、4 | 缺口 3 可报告；按重排策略确认后计丢失 |
| 重复与乱序 | 1、2、2、4、3 | 重复 1 次，迟到可识别，不能重复保存业务记录 |
| 回绕与重启 | 独立模算术最大值到0；持久化到上限后换会话到0 | 验证模差为1，但同一session回绕被拒绝，新session主键不冲突 |
| 断开半帧 | 旧连接半帧后同一数据会话的新连接合法帧 | 旧半帧清除，新帧正确解码 |
| 收尾对账 | 正常与异常混合 10000 帧 | 真值、拒绝、重复、有效保存按定义闭合 |

## Reconcile Units and Persistence Boundaries

分别报告timeout_events、timeout_discarded_bytes、disconnect_discarded_bytes、noise_bytes、invalid_headers、crc_failures；事件和字节不可相加为丢失帧数。使用解析器的字节守恒式核对已接收输入，超大拒绝块在适配器另记。半帧断连应给出残留字节及无法确定完整丢失帧数的原因。

源端真值按记录身份对账；接收端字节对账和业务去重分别报告。Persisted ACK要注明flush/fsync或SQLite同步配置，保存失败不得增加persisted_records；确认丢失重发仍按原主键处理。

## Limits & Evidence

TCP 不适合用“随意丢底层包”模拟应用帧缺失：传输层会重传，应在编码前或故障注入层删除整帧，并说明注入位置。CRC 不是认证，测试网络只用本地可信环境。若改串口，必须重新测吞吐、超时和读取分片，不能直接沿用环回性能。

交付协议说明、源码、黄金样本、故障清单、README、测试报告和采集文件哈希。当前阶段仅完成设计，异常测试结果与运行截图留待实现后生成。数据对账与备份原则见 [数据完整性与工程安全](../05-research-engineering/03-data-integrity-security.md)。
