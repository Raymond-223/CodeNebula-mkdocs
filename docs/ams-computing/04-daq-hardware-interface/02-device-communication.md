---
title: Device Communication & Protocols
---

# Device Communication & Protocols

## Introduction

串口输出十六进制字节，并不会自动告诉软件哪里是一条记录。UART、SPI、I²C 和 Ethernet 解决不同层面的传输问题，应用仍要约定数据帧、版本、单位和错误处理。本章设计一个可复查的教学协议。

## Interface Selection

| 接口 | 软件可见特点 | 必须确认的参数 |
|---|---|---|
| Universal Asynchronous Receiver/Transmitter（UART） | 异步串行字节流，常通过 tty 或串口库读取 | 波特率、数据位、校验位、停止位、流控 |
| Serial Peripheral Interface（SPI） | 主控发起同步传输，通过片选选择设备 | 时钟模式、位序、事务长度、寄存器协议 |
| Inter-Integrated Circuit（I²C） | 地址化共享总线，控制器发起读写 | 地址宽度、寄存器寻址、重复起始和错误语义 |
| Ethernet | 链路承载网络协议，可上接 IP/TCP/UDP | 网络地址、传输协议、MTU、认证和应用帧 |

这些接口不处于完全相同的抽象层。UART 不等于完整电气标准，Ethernet 不等于 TCP；这里只要求按设备公开手册配置软件，不讨论接线和电压设计。对 UART 的 8N1，每 8 个数据位通常需要起始位和停止位共 10 位，115200 bit/s 理想上限约 11520 B/s，尚未扣除应用帧和间隔。

## Decode the Interface Vocabulary Before Configuration

tty源自终端设备接口，Linux串口常通过/dev/tty*节点暴露；termios是配置终端属性的系统接口，用于波特率、原始输入模式等，不提供应用分帧。MTU（Maximum Transmission Unit，最大传输单元）是链路一次可承载的上层协议数据大小，TCP可能跨多个包传一帧，因此应用帧长不能根据一次recv或一个MTU猜测。

## UART: Find a Byte Without a Shared Clock

UART 两端不共享一条逐位时钟线，而事先约定波特率及帧格式。线路空闲通常为逻辑1，起始位拉到0提示接收端开始按约定间隔采样，随后传数据位、可选校验位和停止位。常见8N1表示8个数据位、无校验、1个停止位；数据通常低位先传，但必须确认设备约定。波特率是单位时间传输的符号数，单位为Baud；连续两个相同符号可以没有电平变化，但仍占两个符号时隙；对这里每符号一比特的简单配置，才可直接按bit/s计算。

![UART字节帧与采样时刻](../assets/diagrams/uart-timing.svg)

发送0x41（二进制01000001）的8N1序列可写为：起始0，数据 `1,0,0,0,0,0,1,0`，停止1，共10位。115200配置下每位约8.68微秒，一字节占约86.8微秒，不计间隔时上限为11520字节/s。0x41的8位中有两个1，偶校验位取0使总数仍为偶数，奇校验位取1；它不是CRC，也不能检测所有偶数位翻转。校验位只能检测部分错误，不负责消息边界和完整性；串口读取一次仍可能只有半帧。

软件打开正确tty设备后配置波特率、位数、校验、停止位、流控和超时，再循环读取字节交给解析器。两端配置不一致可能产生乱码、帧错误或无数据；不能通过强行忽略异常来恢复正确字节。这里不要求购买或接线真实硬件。

## SPI: A Clocked Transaction Under Chip Select

SPI 常由主控（Controller，传统称Master）提供 SCLK 时钟，并用 CS（Chip Select，片选）选择目标；MOSI 是主控向外发送的数据线，MISO 是目标返回的数据线，现代文档也可能使用不同命名。共享时钟使双方按约定边沿移入和采样比特，不需要每字节额外起始位。CPOL（Clock Polarity）定义时钟空闲电平；CPHA（Clock Phase）定义在离开空闲的第一条边沿采样还是在第二条边沿采样。模式0即CPOL=0、CPHA=0，空闲低、上升沿采样；其他模式须按手册同时核对采样与改变数据边沿。

![SPI模式0四路信号与采样边沿](../assets/diagrams/spi-timing.svg)

假设教学设备约定“地址最高位置1表示读，低7位为寄存器号”，要读0x12可在CS有效期间先移出0x92，再移出一个占位字节0x00以继续产生8个时钟。第一次返回字节可能无意义，第二次才是寄存器值。SPI通常在发送的同时也接收，读操作仍需要时钟，不是先发完命令后设备自行把数据推到内存。

这个0x92命令是教学设备约定，SPI标准并不统一寄存器命令格式。软件应将这两字节作为一次保持CS的事务提交，再取返回数据。Linux spidev的复合事务接口可以表达连续传输；分开调用write和read可能让CS在中间释放，破坏设备命令语义。检查手册后再选事务边界，不能只看每次系统调用是否成功。

## I2C: Address, Acknowledge & Combined Read

I²C用SCL时钟和SDA数据线，在共享总线上通过地址选择设备。START是在SCL为高时SDA由高到低，STOP是在SCL为高时SDA由低到高；普通数据位在约定时钟阶段保持有效。常见7位地址后附1位读写方向，发送字节后第9个时钟由接收方给ACK或NACK。ACK只说明相应阶段被接受，不证明后续业务含义正确。

![I²C写事务、地址和确认](../assets/diagrams/i2c-timing.svg)

以地址0x48、寄存器0x10的一字节读为例：START → 发送地址加写方向 → 收ACK → 发送寄存器0x10 → 收ACK → 重复START → 同一地址加读方向 → 收ACK → 设备发送数据 → 主控发NACK表示不再读取 → STOP。这里先写寄存器选择，再读值；重复START让两个消息组成组合事务。软件API常接收7位地址0x48，而不是自己左移拼成地址字节后仍当7位地址传入。

目标未响应、地址错误或当前不能接受时可能NACK。读取最后一个字节后由主控发NACK却可以是正常收尾，所以不能把所有NACK都标成设备损坏。总线协议描述时序与寻址，设备手册定义寄存器含义；超时、重试和副作用仍由软件契约管理。

参考：[Linux SPI用户接口](https://docs.kernel.org/spi/spidev.html)、[I²C事务](https://docs.kernel.org/i2c/i2c-protocol.html)、本章Sources中的NXP规范。

## Packet Frame

教学帧按 Big-endian 编码，CRC 覆盖前 21 字节，不含自身：

| 偏移 | 长度 | 字段与含义 |
|---|---|---|
| 0 | 2 | Magic `A5 5A`，辅助同步 |
| 2 | 1 | Version，固定 1 |
| 3 | 2 | Payload length，v1 仅允许 4，其他值立即拒绝 |
| 5 | 4 | Sequence，无符号递增计数 |
| 9 | 8 | Timestamp，UTC Unix 毫秒 |
| 17 | 4 | Payload，binary32 模拟温度 |
| 21 | 2 | CRC，16 位，大端 |

总长为 23 字节。CRC 采用多项式 `0x1021`、初始值 `0xFFFF`、不反射、最终异或 `0x0000`，即常称的 CRC-16/IBM-3740（CCITT-FALSE）参数组。只说“CRC16”无法确保兼容。Checksum 的加和较简单，Cyclic Redundancy Check（CRC）用模 2 多项式除法的余数检测错误：移位相当于乘 $x$，异或相当于加减。给定生成多项式才能讨论检错性质；它不能防恶意篡改。

```python
import binascii, struct
header = struct.Struct(">2sBHIQ")
body = header.pack(b"\xa5\x5a", 1, 4, 7, 1735689600000)
body += struct.pack(">f", 21.5)
crc = binascii.crc_hqx(body, 0xFFFF)
frame = body + struct.pack(">H", crc)
assert len(frame) == 23
assert binascii.crc_hqx(b"123456789", 0xFFFF) == 0x29B1
assert binascii.crc_hqx(frame[:-2], 0xFFFF) == int.from_bytes(frame[-2:], "big")
print(frame.hex())
```

标准检查串结果 `0x29B1` 是独立对照点；还应在目标设备实现上互验，而不是只让同一函数同时充当发送器和验证器。

## Calculate CRC One Bit at a Time

先用小规模多项式除法理解算法：信息位 `1101`，生成多项式位串 `1011`，次数为 3，因此给信息末尾补三个零得到 `1101000`。对最高位为 1 的当前位置异或 `1011`：第一次剩 `0110000`，再对下一处最高位异或后为 `0011100`，再变为 `0001010`，最后得到余数 `001`。操作都是模 2 加减，异或不会产生进位。这个三位示例只说明机制，不是正文协议使用的 CRC16。

CRC-16/IBM-3740 用 16 位寄存器。每个输入字节先与寄存器高八位异或，再重复八次“取最高位 → 左移 → 若原最高位为1则异或0x1021 → 保留低16位”。初始为0xFFFF、不反射、最终不额外异或，才得到这里的参数组。CRC 检测意外损坏，不提供身份认证和抗恶意篡改能力，攻击者可以修改内容后重算 CRC。

```python
import binascii
def crc16(data):
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ (0x1021 if crc & 0x8000 else 0)) & 0xFFFF
    return crc
assert crc16(b"123456789") == 0x29B1
assert crc16(bytes(range(256))) == binascii.crc_hqx(bytes(range(256)), 0xFFFF)
```

## Acknowledge a Byte and Compare Modular Sequences

I²C的ACK是第9个时钟期间接收方把SDA拉低，NACK是接收方释放SDA使其为高；控制器发送地址/数据时，在ACK阶段必须释放SDA，不应双方同时强驱。总线字节ACK不等于应用数据已保存。

若只研究32位模序号，差值d=(new-old) mod 2^32。old=4294967295、new=0得到d=1；old=10、new=9得到d=4294967295，在假设乱序/前进跨度小于2^31时视为旧数据；d=0为重复，d=2^31无法判定。这个有限窗口假设必须明确。

本教材持久化契约另外规定：同一数据会话禁止回绕，必须在回绕前切换session_id；因此不能把上述模比较示例直接作为无限期数据库主键方案。P3同时验证模算术和会话轮换；网络重连只换connection_id。二进制v1帧的seq/time_ms/value加握手device_id/session_id及校验生成quality，组成统一六字段记录。

## Implement a Bounded Incremental Parser

协议头 HEADER 为17字节，PAYLOAD为4字节，CRC为2字节；先得到完整17字节头就验证版本和长度，不等到载荷到齐。下面是可以独立运行的 v1 解析器。它只实现本章固定 23 字节帧，不假装支持未来任意载荷。缓冲保存尚未完成的候选帧；每次输入可返回零条或多条记录。`now` 由调用方传入本机单调时间，便于测试超时而无需睡眠；截止按尚未完成候选的存留时间计算，不因不断收到碎片而无限延长。连接断开必须调用 `reset`。没有新数据时，接收循环也必须定期调用 `feed(b"", time.monotonic())`，否则纯解析对象没有后台任务，无法自行触发超时。调用者传入的 now 必须单调不减。

```python
import binascii, collections, struct
MAGIC = b"\xa5\x5a"
HEADER = struct.Struct(">2sBHIQ")
PAYLOAD = struct.Struct(">f")
CRC = struct.Struct(">H")
FRAME_SIZE = HEADER.size + PAYLOAD.size + CRC.size
def encode(seq, value):
    body = HEADER.pack(MAGIC, 1, PAYLOAD.size, seq, 1735689600000)
    body += PAYLOAD.pack(value)
    return body + CRC.pack(binascii.crc_hqx(body, 0xFFFF))
class Parser:
    def __init__(self):
        self.buf = bytearray()
        self.arrival = []
        self.errors = collections.Counter()
    @property
    def since(self):
        return self.arrival[0] if self.arrival else None
    def reset(self, reason="disconnect"):
        if reason not in ("disconnect", "timeout"):
            raise ValueError("unknown reset reason")
        self.errors[reason + "_discarded_bytes"] += len(self.buf)
        self.buf.clear(); self.arrival.clear()
    def drop(self, count):
        del self.buf[:count]; del self.arrival[:count]
    def feed(self, data, now):
        if len(data) > 4096:
            raise ValueError("input chunk exceeds limit")
        if self.since is not None and now - self.since >= 2:
            self.errors["timeout_events"] += 1; self.reset("timeout")
        self.errors["received_bytes"] += len(data)
        self.buf.extend(data)
        self.arrival.extend([now] * len(data))
        output = []
        while self.buf:
            start = self.buf.find(MAGIC)
            if start < 0:
                keep = int(self.buf[-1:] == MAGIC[:1])
                self.errors["noise_bytes"] += len(self.buf) - keep
                self.drop(len(self.buf) - keep)
                break
            if start:
                self.errors["noise_bytes"] += start
                self.drop(start)
            if len(self.buf) < HEADER.size:
                break
            magic, version, length, seq, stamp = HEADER.unpack(self.buf[:HEADER.size])
            if version != 1 or length != PAYLOAD.size:
                self.errors["invalid_headers"] += 1
                self.errors["invalid_header_discarded_bytes"] += 1
                self.drop(1); continue
            if len(self.buf) < FRAME_SIZE:
                break
            body = bytes(self.buf[:HEADER.size + length])
            expected, = CRC.unpack(self.buf[len(body):FRAME_SIZE])
            if binascii.crc_hqx(body, 0xFFFF) != expected:
                self.errors["crc_failures"] += 1
                self.errors["crc_discarded_bytes"] += 1
                self.drop(1); continue
            value, = PAYLOAD.unpack(body[HEADER.size:])
            output.append((seq, stamp, value))
            self.errors["accepted_bytes"] += FRAME_SIZE
            self.drop(FRAME_SIZE)
        assert len(self.buf) == len(self.arrival)
        return output
frame = encode(7, 21.5)
assert (HEADER.size, PAYLOAD.size, CRC.size, FRAME_SIZE) == (17, 4, 2, 23)
for split in range(1, FRAME_SIZE):
    p = Parser()
    assert p.feed(frame[:split], 0) == []
    assert p.feed(frame[split:], .1) == [(7, 1735689600000, 21.5)]
p = Parser()
assert len(p.feed(frame * 3, 0)) == 3
bad = bytearray(frame); bad[17] ^= 1
assert len(p.feed(b"noise" + bad + frame, .2)) == 1
assert p.errors["crc_failures"] >= 1
wrong = bytearray(frame[:17]); wrong[3:5] = b"\xff\xff"
assert p.feed(wrong, .3) == [] and p.errors["invalid_headers"] >= 1
assert len(p.feed(frame, .4)) == 1
# Regression: an old one-byte magic candidate becomes noise; new candidate starts at 1.9.
p = Parser(); p.feed(MAGIC[:1], 0)
p.feed(b"X" + frame[:10], 1.9)
assert p.since == 1.9
assert len(p.feed(frame[10:], 2.1)) == 1 and p.errors["timeout_events"] == 0
# Same candidate must NOT restart its deadline when fragments arrive.
p = Parser(); p.feed(frame[:5], 0); p.feed(frame[5:10], 1.9)
assert p.since == 0
assert p.feed(b"", 2.0) == [] and p.errors["timeout_events"] == 1
p = Parser(); p.feed(frame[:10], 0); p.reset()
assert len(p.feed(frame, .1)) == 1
print("parser split/merge/CRC/header/candidate-switch/idle-timeout: PASS")
```

计时与字节具有同一生命周期：`arrival[i]` 记录 `buf[i]` 到达时刻，丢弃任何前缀必须同时移除两边。`since` 从当前首字节读取，候选换成新同步头时自然取得新时间，同一候选继续收片则保持原截止。这种逐字节时间记录适合有界教学实现；高吞吐实现可按输入片段保存时间区间，但必须维持同样的不变量。

先读前三个分支：找不到完整 Magic 时，仅保留最后可能是同步头首字节的部分；找到 Magic 但头不完整就等待；头完整但版本或长度错误则丢一个候选字节重新找头，不能按伪长度申请巨大内存。CRC 失败也逐字节重同步，因此损坏帧后跟着好帧时仍能恢复。成功路径才提交记录并消费完整23字节。

输入块限制为4096字节，每轮消耗数据或退出等待，解析结束时残留量小于23字节；暂时峰值仍包含一次输入块，不能把“残留小”说成“从未分配4096字节”。上游若传超大块，本例拒绝，调用者应分段。CRC 验证后的数值还可能是 NaN 或业务越界，须由数据质量层拒绝；序号去重和会话重置由 P3 上层承担，不能与帧边界算法混成一个难以测试的模块。

![等待、错误恢复与成功提交的状态转换](../assets/diagrams/frame-state.svg)

测试遍历所有拆分点，并验证17字节头立即拒绝、候选切换不继承超时、同一候选不续期和空输入轮询超时。回归时间线为：0秒收到孤立A5，1.9秒发现旧字节只是噪声并收到新帧前10字节，2.1秒补齐，新帧只等待0.2秒，应成功。实际串口适配还需要明确 `tty` 参数；tty 是 Linux 终端设备接口家族，串口常经其暴露为设备节点，它本身不是统一的应用数据格式。

## Timeout Recovery Deliberately Discards Buffered Prefixes

本例采用“候选超时则清空当前全部缓冲”的简单恢复策略，不保证保留已经混入缓冲的新正确帧前缀。反例：0秒收到一个合法但残缺的17字节头；1.9秒又收到正确新帧前5字节，缓冲共22字节，尚不足以验证旧候选CRC；2.1秒剩余18字节到达时，旧候选达到截止，reset丢掉22字节，包括新帧的5字节前缀。余下18字节通常不能单独还原新帧。

这与V2的错误计时继承不同：这里旧候选确实超时，损失来自选择了清空整个缓冲。现有回归同时验证“噪声已被识别后新候选不继承旧时间”和“旧候选尚未判坏时，清空策略可能损失新前缀”。后者是明示的策略代价，不应伪称已无损恢复。

若业务更重视恢复能力，可以只淘汰旧候选起始字节，再循环扫描残余字节，并按每个候选自己的到达时间检查截止。但同步标志也可能出现在载荷内；这种策略需要额外验证CRC、扫描成本及误候选处理，仍不保证恢复所有被截断的帧。1.0不在临近冻结时替换算法，而是固定当前行为、记录损失并由上层按序号报告缺口。


## Reconcile Bytes Without Inventing a Frame Loss Count

errors计数器中timeout_events按事件计，timeout_discarded_bytes和disconnect_discarded_bytes按字节计，noise_bytes是扫描丢弃的噪声字节，invalid_headers与crc_failures按候选失败计。坏头/坏CRC各先丢一个字节，后续扫描可能把同一损坏帧余部算入噪声，因此这些事件数不能相加为丢失帧数。额外的invalid_header_discarded_bytes、crc_discarded_bytes用于严格字节守恒：

接收字节 = accepted_bytes + 当前缓冲字节 + noise_bytes + 两类候选丢弃字节 + timeout_discarded_bytes + disconnect_discarded_bytes。

例如只收到合法帧前10字节，随后断连，reset()增加disconnect_discarded_bytes=10并清空时间状态。接收方知道丢弃10字节，却不知道来源是否还生成过后续完整帧；不能声称“确定丢了一帧”。feed拒绝的超大块不计入解析器received_bytes，由输入适配器另记rejected_input_bytes。固定超时清空行为保留；对账现在能区分原因与单位。

## Incremental Parsing & Recovery

解析器保留一个有界字节缓冲，状态依次为寻找 Magic、等待固定头、验证版本和长度、等待完整帧、验证 CRC、输出记录。输入可能在任何字节处分割，也可能一次包含多帧。帧头宣称超过最大长度时立即拒绝，不能照长度无限分配。CRC 失败后可丢弃候选头的第一个字节再扫描同步标志；Magic 也可能出现在载荷内，仍要用长度、版本和 CRC 共同判断。每次循环必须消耗字节或等待更多输入，防止坏数据引发空转。

Timeout 终止长期不完整帧，重连清空旧缓冲。序号采用 32 位模运算时，差值的解释需要会话和有限乱序窗口；设备重启不能直接当成丢了几十亿条。遥测是否重传应由完整性和延迟目标决定；请求重发则要幂等 ID，见 [网络与通信](../03-monitoring-systems/02-networking-communication.md)。完整异常矩阵见 [P3——数据采集与设备通信模拟器](../projects/p3-daq-device-communication.md)。

## Engineering Applications & Self-check

先用固定十六进制输入建立黄金样本，再测试逐字节输入、连续多帧、坏长度、载荷损坏和噪声前缀。CRC 正确只支持“传输字节未被该校验发现损坏”，不能支持“温度单位正确”。字节序主讲见 [科学数据格式与数据模型](../02-scientific-data/01-scientific-data-models.md)，本章只应用约定。

## Sources

- [Python 二进制转换与校验文档](https://docs.python.org/3.12/library/binascii.html)：crc_hqx 多项式与初始值接口。
- [CRC 参数目录](https://reveng.sourceforge.io/crc-catalogue/16.htm#crc.cat.crc-16-ibm-3740)：参数组与检查值。
- [Linux 串口接口文档](https://www.kernel.org/doc/html/latest/driver-api/serial/driver.html)：串行驱动边界。
- [NXP I²C 规范](https://www.nxp.com/docs/en/user-guide/UM10204.pdf)：总线事务与寻址。

## Learning Connections

[Domain Overview](index.md) · [Previous: Data Acquisition Systems](01-data-acquisition-systems.md) · [Next: Computer Architecture for I/O](00-computer-io-architecture.md)
