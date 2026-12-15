---
title: Networking & Communication
---

# Networking & Communication

## Introduction

设备连续调用两次发送，接收端却一次得到两条消息，这不是 TCP 传错了数据，而是程序错误地假定发送调用定义消息边界。本章从传输机制推到可运行的最小协议，适用 Python 3.12 与常见操作系统 Socket API。

## TCP/IP & Socket Lifecycle

Internet Protocol（IP）负责将包寻址并转发到主机。Transmission Control Protocol（TCP）在其上提供有序字节流，借助序号、确认、重传、流量控制和拥塞控制管理传输；User Datagram Protocol（UDP）提供保留数据报边界的传输，不保证到达、去重或顺序。UDP 也受链路和拥塞约束，不能把“不重传”视为固定低延迟保证。

Socket 是操作系统提供的通信端点抽象，进程通过句柄读写它，并非另一种与 TCP 并列的传输协议。Client 主动连接，Server 绑定地址和端口后监听；`accept` 返回已连接 Socket，监听 Socket 继续服务后续连接。TCP 通常通过 SYN、SYN-ACK、ACK 三次握手同步双方初始序号，应用的 `connect` 在操作系统完成连接建立后返回。

发送进入本机发送缓冲区，网络包经路由到对端接收缓冲区，应用再读取。缓冲区吸收调度和传输的速度差，但容量有限；接收方持续不读会反向影响发送。正常关闭可通过 FIN 关闭一个方向，对端读完缓存后 `recv` 返回空字节串；连接复位是异常终止。FIN/ACK 可能合并或交错，不必强行记成每次恰好四个包。

## Follow Bytes Through the Socket Lifecycle

![连接 API 与发送、接收缓冲的关系](../assets/diagrams/tcp-buffers.svg)

服务端先 `socket → bind → listen`，此时只建立监听入口，没有某台客户端的业务字节。客户端 `connect` 完成连接后，服务端 `accept` 产生另一只已连接 Socket。后续读取来自已连接 Socket，而非监听 Socket。客户端把 `ABC`、`DEF\n` 分两次写入，本机缓冲可能先有 `ABC`，随后有 `ABCDEF\n`；接收方可能先读到 `AB`，再读到 `CDEF\n`。只有应用缓冲累计到换行，才能提交一条记录。

`sendall` 不保留这两次调用的边界，`recv(4096)` 的数字是本次最多读取量，也不是“必须等满4096字节”。缓冲存在是因为两个进程、内核和网络不能保证同步运行。超时设置应先于创建文件包装器；包装器超时后内部缓冲可能处于不适合继续使用的状态，所以此最小例子选择关闭连接，不在同一包装流上盲目继续。

Idempotency（幂等性）指重复执行同一个逻辑请求仍产生同样的最终业务效果，而不只是返回相同字符串。例如“将目标状态设为停止”可以设计为幂等，“再增加一次计数”默认不是。Exponential Backoff（指数退避）把连续失败的等待按倍数增加并设上限，再加随机抖动以避免所有客户端同时重连；它减少压力，却不提供请求已执行或未执行的证据。

JSON Lines 指每行一份独立 JSON 值、用换行分帧的文本约定。它不意味着可以把任意未转义的多行文本直接插入消息，也不意味着字段自动通过验证。真正长连接的二进制增量解析，请继续阅读设备通信篇的完整实现。

## Framing & Serialization

Framing（分帧）从连续字节中划出消息，Serialization（序列化）将记录编码成字节，二者不同。这里UTF-8 JSON按换行分帧，每帧含换行最多4096字节。前篇[严格JSON校验](../02-scientific-data/01-scientific-data-models.md#strict-json-is-only-the-first-gate)的decode实现随包放在examples/network/telemetry.py，拒绝非标准常量、重复字段、bool冒充整数、1e400及越界值；编码使用allow_nan=False。

下面分帧实现与examples/network/framing.py一致，服务端实际使用它，不在测试中另外实现简化版本。feed可以一次返回多条完整行；finish在EOF拒绝残留半帧。

```python
class FrameDecoder:
    def __init__(self, limit=4096):
        self.limit, self.pending = limit, bytearray()
    def feed(self, chunk):
        if len(chunk) > self.limit:
            raise ValueError("chunk too large")
        self.pending.extend(chunk)
        lines = []
        while b"\n" in self.pending:
            end = self.pending.index(10) + 1
            if end > self.limit:
                raise ValueError("frame too large")
            lines.append(bytes(self.pending[:end]).decode("utf-8"))
            del self.pending[:end]
        if len(self.pending) >= self.limit:
            raise ValueError("unterminated frame too large")
        return lines
    def finish(self):
        if self.pending:
            raise ValueError("incomplete frame at EOF")
```

进入examples/network，终端一运行python server.py，终端二运行python client.py。以下为完整服务端；它接收一个连接，处理其中全部完整帧，EOF后退出。setsockopt设置Socket选项，SOL_SOCKET选择套接字层，SO_REUSEADDR方便重启服务重新绑定地址，具体复用规则依系统，并不允许任意抢占别人监听端口。

```python
import json, socket
from framing import FrameDecoder
from telemetry import decode
with socket.socket() as server:
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 8765)); server.listen(1)
    conn, _ = server.accept()
    conn.settimeout(2)
    parser = FrameDecoder()
    with conn:
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                parser.finish(); break
            for line in parser.feed(chunk):
                item = decode(line)
                reply = {"ack": item["seq"], "stage": "accepted"}
                conn.sendall(json.dumps(reply, allow_nan=False).encode("utf-8") + b"\n")
```

客户端连续发送序号7和8，故意把第一条分片，服务端无论一次recv得到多少都逐帧处理。makefile("rb")为Socket创建二进制文件包装器，便于readline，但它有自己的缓冲；超时后关闭连接，不在该包装器上继续尝试恢复。

```python
import json, socket
record = {"device_id": "A", "session_id": "s1", "seq": 7,
          "time_ms": 1735689600000, "value": 21.5, "quality": 1}
frame = json.dumps(record, allow_nan=False).encode("utf-8") + b"\n"
second = json.dumps({**record, "seq": 8}, allow_nan=False).encode("utf-8") + b"\n"
with socket.create_connection(("127.0.0.1", 8765), timeout=2) as conn:
    conn.sendall(frame[:5]); conn.sendall(frame[5:] + second)
    conn.shutdown(socket.SHUT_WR)
    with conn.makefile("rb") as stream:
        replies = []
        for _ in range(2):
            line = stream.readline(4097)
            if len(line)>4096 or not line.endswith(b"\n"):
                raise ValueError("invalid reply")
            replies.append(json.loads(line))
        assert replies == [{"ack":7,"stage":"accepted"},{"ack":8,"stage":"accepted"}]
        print(replies)
```

本例坏帧会终止当前教学连接，正式P2须隔离连接错误并分类计数。模块用于同一目录的运行，不需要安装本地包；三个正文程序均与交付模块逐字比对。

## Four Different Acknowledgments

| 确认 | 承诺的边界 |
|---|---|
| TCP ACK | 传输层确认字节，不证明应用已读取 |
| Received ACK | 应用已收到完整消息，不证明字段有效 |
| Accepted ACK | 通过约定模式及业务验证，不证明已保存 |
| Persisted ACK | 达到协议约定的持久化边界，须写明断电/进程故障模型 |

本节服务端仅发Accepted ACK，因为decode已经校验六字段；quality=0表示合法但不可用于普通统计的标记，不构成有效新测量。它没有数据库，绝不能将accepted解释为persisted。需要保证落盘的P2/P3必须由存储成功路径生成Persisted ACK；确认丢失后重传保留原数据主键，接收端返回已保存结果而不重复写入。

## Four Different Time Limits

| 机制 | 测量对象 | 适合解决的问题 |
|---|---|---|
| Socket Timeout | 一次底层阻塞操作等待多久 | 不让一次底层读写无限等待；具体API可能另有总耗时语义 |
| Frame Deadline | 从当前候选帧开始到完整消息完成的总时长 | 防止对端缓慢滴入字节却永远不交付完整消息 |
| Idle Timeout | 自最近收到字节以来的连续空闲时长 | 检测通信停顿；收到字节通常会重置它 |
| Heartbeat Timeout | 自最近有效心跳以来的时长 | 判断约定的存活信息是否新鲜，而不替代业务数据新鲜度 |

`settimeout(2)`配合`makefile().readline()`不能承诺一条应用帧两秒内完成：readline可能触发多次底层读取，对方持续送少量数据时，每次等待都未超时，但总耗时很长。Python某些操作例如sendall还规定整个调用的超时口径，必须查看具体API，不能把所有函数的行为概括成完全相同。

Frame Deadline应在候选开始时记单调时刻，等待前计算剩余预算，并同时限制缓冲长度；后续收片不能重置总期限。Idle Timeout则故意随有效字节到达推进，两者回答不同问题。后面的二进制解析器以首字节到达时间实现候选期限，但调用方仍须定期feed空输入来检查，且它明确采用超时清空策略。

本章的最小TCP示例演示连接与分帧，只设置Socket超时，不把它当成完整的Frame Deadline实现。文件包装器发生超时后关闭连接，避免继续依赖可能不一致的内部缓冲。参考 [Python Socket超时接口](https://docs.python.org/3.12/library/socket.html#notes-on-socket-timeouts)。

## Failure, Heartbeat & Reconnection

设置 Socket Timeout 是为相应阻塞调用约束等待，超时说明当前没有在期限内完成，不能证明对端崩溃。读取超时后，本例直接关闭连接；对 `makefile` 流继续使用要特别谨慎，因为超时可能使内部缓冲状态不可用。长期协议最好维护显式接收缓冲和解析状态，重连后清空旧连接的半帧，但保留数据会话身份以便去重。

Heartbeat 定期发送存活及业务状态，接收端用单调时间判断新鲜度。重连可采用有上限的指数退避和随机抖动，恢复连接后重新握手、验证模式版本并重建状态。若发送指令后丢失确认，不能区分“未执行”与“执行后回包丢失”；应通过请求 ID、幂等操作和执行结果查询处理，不能无条件重试。

## Engineering Applications & Self-check

`sendall` 成功只证明本机发送流程完成，不证明对端业务已保存；若协议承诺Persisted ACK，必须在所需持久化阶段之后发出，Accepted ACK则只承诺验证通过。TCP 保序也不提供认证或加密，跨不可信链路应使用 TLS。再读 [设备通信与协议](../04-daq-hardware-interface/02-device-communication.md) 比较二进制帧，读 [可观测性与系统可靠性](04-observability-reliability.md) 设计可诊断重连。

## Sources

- [RFC 9293：TCP 标准](https://www.rfc-editor.org/rfc/rfc9293)：TCP 标准、状态及字节流语义。
- [RFC 768：UDP 标准](https://www.rfc-editor.org/rfc/rfc768)：UDP。
- [Python 套接字文档](https://docs.python.org/3.12/library/socket.html)：操作、超时与文件包装限制。

## Learning Connections

[Domain Overview](index.md) · [Previous: Monitoring Architecture & Data Flow](01-monitoring-architecture.md) · [Next: Concurrency & Real-time Data Processing](03-concurrency-real-time-processing.md)
