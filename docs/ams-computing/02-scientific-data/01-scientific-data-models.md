---
title: Scientific Data Formats & Data Models
---

# Scientific Data Formats & Data Models

## Introduction

同样的四个字节可以被解释为整数、浮点数或字符。文件扩展名只提供线索，真正决定含义的是数据模型：字段、类型、单位、时间基准和版本。这里以教学模拟温度记录说明从字节到事件的过程，不使用真实 AMS 数据。

## Records, Events & Metadata

Record 是一条按模式组织的记录；Event 是具有业务意义的一次发生，可能包含多条通道记录。CSV 表格和 JSON 对象属于结构化数据，日志自由文本或图像通常不能直接按同一行列模式处理。Metadata 描述数据本身，例如单位、设备标识、校准版本和采样频率；把它从分析流程中丢掉，即使数值保持不变，也可能使结果不可解释。

CSV 容易交换，但不自带强类型，逗号和换行还可能在引号字段内部。JSON 适合嵌套结构，但标准 JSON 不包含 NaN，时间和二进制需约定编码。二进制紧凑而解析严格，必须约定字段宽度、字节序和浮点格式。文本 UTF-8 编码解决字符到字节的问题，不解决 `value` 的单位问题。

## One Telemetry Contract

贯穿SQL、监控及P1/P2/P3的标准记录为：

```json
{"device_id":"A","session_id":"s1","seq":7,"time_ms":1735689600000,"value":21.5,"quality":1}
```

device_id是稳定设备身份；session_id是设备启动或序号空间重置时生成的数据会话身份，必须避免重复使用；seq是该会话内0至4294967295的记录编号。同一会话不得回绕，达到上界后必须先建立新数据会话再从0开始；网络临时重连只更换接收端connection_id，保持原数据身份，未确认重传仍使用原session_id和seq。三元组(device_id,session_id,seq)因此能在数据库中去重。

time_ms是来源事件的UTC Unix毫秒；value在本教学温度模式中为有限数值，单位Celsius、范围[-273.15,1000]；quality=1有效、0标记不可用于普通统计。两种质量都要求合法的有限value；确实缺测时记录拒绝或单独缺测事件，不用NaN冒充读数。JSON禁止bool冒充seq或quality。模式版本（Schema Version）为接口字段及语义的版本，本例在配置/握手中约定v1，不在每条记录重复。

接收端另维护received_ms（本机UTC接收时间）、received_monotonic（本机单调接收时刻）和connection_id；这些字段不修改来源主键。早期16字节/23字节二进制例子只携带seq、time_ms、value，设备和数据会话由握手提供，质量由校验层生成，明确省略的字段不能被猜测。小型数组分析可只投影value和quality，投影不是另一套完整遥测模式。

Serialization（序列化）把内存记录按约定编码成可存储或传输的字节；Deserialization（反序列化）从字节恢复对象。成功恢复对象还要验证模式与业务含义，不能把它等同数据有效。

## Decode the Format String Before Decoding Data

`>IQf` 不是任意缩写。`>` 规定大端、标准尺寸且不插入原生对齐填充；`I` 是 4 字节无符号整数，`Q` 是 8 字节无符号整数，`f` 是 4 字节 IEEE 754 单精度浮点数。因此偏移依次是 0、4、12，总长为 16。序号 7 的前四字节是 `00 00 00 07`；若误按小端读取，将得到 117440512，而非 7。解析往往不会抛异常，却已经把含义读错。

再看浮点数：21.5 的二进制是 `10101.1`，正规化为 $1.01011_2\times2^4$。符号位为 0，指数存为 $4+127=131$，小数部分按 binary32 放入尾数域，编码为 `41 AC 00 00`。这说明“按字节读取成功”和“单位及类型正确”是不同层次。没有格式说明时，不应通过反复尝试字节序直到数值看起来合理来解释科研数据。

## From Bytes to Records

下面协议只有一个固定记录：无符号 32 位序号、无符号 64 位 UTC 毫秒时间戳、IEEE 754 binary32 温度，共 16 字节，全部采用 Big-endian。这里 Timestamp 指从 Unix epoch 起的毫秒数，教学中不处理闰秒；真实系统必须确认时间尺度。Little-endian 将最低有效字节放在低地址，网络惯例常使用 Big-endian；发送方和接收方不能各自采用主机默认值。

```python
import struct
from datetime import datetime, timezone
codec = struct.Struct(">IQf")
raw = codec.pack(7, 1735689600000, 21.5)
assert len(raw) == 16
seq, time_ms, value = codec.unpack(raw)
stamp = datetime.fromtimestamp(time_ms / 1000, tz=timezone.utc)
print(seq, stamp.isoformat(), value)
```

结果为序号 `7`、`2025-01-01T00:00:00+00:00` 和 `21.5`。`>` 固定字节序并避免原生对齐填充。长度错误时 `unpack` 会拒绝输入，但长度正确不代表内容正确，程序还要验证时间范围、数值有限性和设备标识。更完整的帧边界与校验见 [设备通信与协议](../04-daq-hardware-interface/02-device-communication.md)。

## Time Series & Provenance

时间序列是带时间索引的一组观测，不保证到达顺序等于发生顺序。每条记录至少区分事件时间和接收时间；UTC（协调世界时）是民用时间尺度；Unix时间通常以1970-01-01T00:00:00Z为原点计秒，不逐个计入闰秒，需确认设备时间尺度。Monotonic Clock（单调时钟）只用于本机经过时长，不受墙钟校时回拨影响，起点没有跨机器日期含义。本机超时用单调时钟，不拿UTC墙钟相减来检测掉线。设备重启可能让序号从零开始，因而身份最好包含设备 ID、会话 ID 和序号。乱序数据按明确窗口整理，不能默认排序后就修复了所有时钟错误。

数据来源追踪（Data Provenance）将原始文件哈希、模式版本、清洗规则、代码提交和输出建立关系。模式升级可以增加可选字段，也可能改变单位或含义；后者即使字段名不变也是破坏性变化。读取器应拒绝未知必需版本，不能猜测。完整性检查包含长度、计数、范围、序号和哈希等不同层次，哈希不代替语义质量检查。

## Strict JSON Is Only the First Gate

标准JSON不含NaN或Infinity，但Python默认解码器兼容地接受这些值，重复键默认保留最后一个。这里主动拒绝非标准常量和重复字段；合法数字文本1e400仍可转成float无穷，所以语法通过后继续检查类型、有限性及范围。编码用allow_nan=False，防止把内部非有限值输出为非标准JSON。网络篇复用同一实现，独立模块为examples/network/telemetry.py。

```python
import json, math
FIELDS = {"device_id", "session_id", "seq", "time_ms", "value", "quality"}
def reject_constant(value):
    raise ValueError("non-standard JSON constant: " + value)
def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field: " + key)
        result[key] = value
    return result
def validate(item):
    if type(item) is not dict or set(item) != FIELDS:
        raise ValueError("exact telemetry fields required")
    for key in ("device_id", "session_id"):
        if type(item[key]) is not str or not 1 <= len(item[key]) <= 64:
            raise ValueError("invalid identity")
    for key, upper in (("seq", 2**32 - 1), ("time_ms", 253402300799999), ("quality", 1)):
        if type(item[key]) is not int or not 0 <= item[key] <= upper:
            raise ValueError("invalid " + key)
    value = item["value"]
    if type(value) not in (int, float) or not -273.15 <= value <= 1000 or not math.isfinite(value):
        raise ValueError("finite in-range value required")
    return item
def decode(line):
    return validate(json.loads(line, parse_constant=reject_constant, object_pairs_hook=unique_object))
record = {"device_id": "A", "session_id": "s1", "seq": 7,
          "time_ms": 1735689600000, "value": 21.5, "quality": 1}
assert decode(json.dumps(record, allow_nan=False)) == record
```

接收器先限制帧长再解析，避免任意大对象；本例time_ms范围仅是编码和日期边界，实际流处理还需依据设备时钟约定限制未来偏差。质量为0的记录可归档但不刷新最后有效数据时间。

## Engineering Applications & Self-check

保存原始输入为只读副本，派生数据放独立目录，并把拒绝记录计入报告。读取 `1000` 时应能明确它是毫秒、秒还是计数，否则不应继续统计。此模型用于 [ROOT 与科学数据工具生态](02-root-data-analysis.md) 的分支定义和 [监控架构与数据流](../03-monitoring-systems/01-monitoring-architecture.md) 的状态更新；模型错误会沿整条数据链传播。

## Sources

- [Python 二进制结构文档](https://docs.python.org/3.12/library/struct.html)：宽度、字节序和对齐。
- [RFC 8259：JSON 标准](https://www.rfc-editor.org/rfc/rfc8259)：JSON 语法与数值限制。
- [Python 日期与时间文档](https://docs.python.org/3.12/library/datetime.html)：时区感知时间。

## Learning Connections

[Domain Overview](index.md) · [Previous: Data Storage & SQL Basics](../01-foundations/05-data-storage-sql.md) · [Next: Python Scientific Stack](03-python-scientific-stack.md)
