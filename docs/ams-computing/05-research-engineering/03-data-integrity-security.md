---
title: Data Integrity & Engineering Security
---

# Data Integrity & Engineering Security

## Introduction

分析结果可能因磁盘损坏、误覆盖、错误单位或凭证泄漏失去可信性。工程安全要围绕可识别的资产和故障建立保护：原始数据、版本记录、服务访问权和结果来源都必须可追踪。本章讨论通用科研工程，不替代目标单位的数据管理制度。

## Checksum, Hash & Authenticity

Checksum 与 CRC 主要检测传输中的意外错误。Cryptographic Hash 如 SHA-256 将任意长度输入映射为固定摘要，对内容变化敏感，适合文件一致性检查；摘要本身不证明来源。如果攻击者能同时改文件和旁边的摘要，就能一起替换。真实性需要受信任渠道的摘要、消息认证码或数字签名；密码存储也不能只用快速 SHA-256。

```python
import hashlib
from pathlib import Path
path = Path("integrity-demo.bin")
path.write_bytes(b"simulated measurement\n")
def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            h.update(block)
    return h.hexdigest()
expected = digest(path)
path.write_bytes(path.read_bytes() + b"changed")
assert digest(path) != expected
```

该例仅操作当前工作目录的模拟文件，逐块计算摘要避免整文件驻留。内容哈希不包含单位、权限或目录关系，运行清单还需要模式和元数据。协议中的 CRC 示例见 [设备通信与协议](../04-daq-hardware-interface/02-device-communication.md)。

## Authentication Requires a Trusted Secret or Key

Message Authentication Code（MAC，消息认证码）使用共享秘密密钥生成验证值，例如Hash-based Message Authentication Code（HMAC，基于哈希的消息认证码）。接收方用同一秘密验证消息，使不知道秘密的修改者不能像重算普通CRC那样轻易生成合法结果。它保护消息真实性与完整性，不自动加密内容；共享密钥双方都能生成验证值，因此也不等于可公开验证的数字签名。密钥若与数据和校验值放在同一公开仓库中，这种信任前提已经被破坏。

## Verify an HMAC Without Confusing It With a Signature

哈希不需要密钥，用于比对内容；MAC依赖共享秘密，用于验证持有该秘密的一方生成了消息；数字签名用私钥签名、公钥验证，可以让不持有私钥的第三方验证，但仍需要可信公钥绑定身份。三者都不自动加密内容。

```python
import hashlib, hmac
key = b"teaching-only-secret-do-not-deploy"
message = b"device=A;seq=7;value=21.5"
tag = hmac.new(key,message,hashlib.sha256).digest()
assert hmac.compare_digest(tag,hmac.new(key,message,hashlib.sha256).digest())
assert not hmac.compare_digest(tag,hmac.new(key,message+b"changed",hashlib.sha256).digest())
```

固定密钥仅为可复算教学值，正式服务通过秘密管理分发和轮换。compare_digest避免普通逐字节比较的明显计时泄漏；HMAC不阻止重放，还需消息身份、序号及协议有效期。

## Backup & Restore

备份的目标是可恢复，而不是多出一个目录。至少考虑工作副本、独立备份和不同故障域的副本，保留历史版本，并对关键数据设置受控不可变策略。单纯镜像同步不能替代有版本和隔离的备份，因为误删可能同步到所有设备；具备历史版本、保留策略及恢复验证的同步系统可以成为备份方案的一部分。恢复演练应在隔离目录执行，核对清单、哈希、记录数及应用可读性。

Recovery Point Objective（RPO）规定可容忍丢失多久的数据，Recovery Time Objective（RTO）规定多久恢复服务。例如每小时备份只能在适当前提下支持最多约一小时的备份间隔损失，若备份早已失败，真实损失会更大。演练恢复 20 GB 数据，读取速度 100 MB/s，理想复制约 200 s；认证、解压、校验和服务恢复还会增加时间，不能把理想吞吐当恢复承诺。

## Permissions, Credentials & Transport

按最小权限分别授权读取原始数据、写派生结果和管理服务。API Key 只通过受控秘密管理或运行环境注入，不进入仓库、Notebook 输出和日志。发现泄漏先撤销或轮换，再排查访问；只删除 Git 当前文件不能撤销已暴露凭证。审计日志记录谁在何时执行何操作、作用对象和结果，同时避免把秘密或整份敏感数据写入审计系统。

Transport Layer Security（TLS）保护传输机密性和完整性，但必须验证证书和目标身份；不能通过关闭验证来解决部署问题。SSH 保护远程会话，不代表落盘数据已被加密或访问策略正确。共享真实科研数据前，确认所有权、授权范围、脱敏要求和保存期限；本知识库与实践仅使用模拟数据。

## Engineering Applications & Self-check

构建可追踪的数据链：输入清单 → 只读原始区 → 有版本的派生区 → 验证后结果区；每个边界检查权限、计数和摘要。让备份失败与凭证轮换也成为有负责人和证据的工作流，见 [科学软件协作](02-scientific-software-collaboration.md)。自查：文件和它旁边的哈希同时被替换，为什么普通哈希比对仍会通过？

## Sources

- [Python 哈希库文档](https://docs.python.org/3.12/library/hashlib.html)：摘要接口。
- [NIST 哈希函数资料](https://csrc.nist.gov/projects/hash-functions)：密码哈希的性质与标准。
- [OWASP 秘密管理指南](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)：凭证生命周期。
- [CERN 开放数据政策](https://opendata.cern.ch/docs/cern-open-data-policy-for-lhc-experiments)：公开数据政策实例，不等于 AMS 内部政策。

## Learning Connections

[Domain Overview](index.md) · [Previous: Scientific Software Collaboration](02-scientific-software-collaboration.md)
