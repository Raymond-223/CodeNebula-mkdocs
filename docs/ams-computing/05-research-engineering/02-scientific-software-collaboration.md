---
title: Scientific Software Collaboration
---

# Scientific Software Collaboration

## Introduction

接手十万行科研软件时，最有效的第一项贡献通常是重现一个小问题，并用团队能审查的方式修复。协作不是会用 Git 命令，而是让假设、变更和证据能由他人接续。版本操作主讲在 [工程工具链](../01-foundations/04-engineering-toolchain.md)，这里关注工作交接。

## Reading an Existing System

先从 README 找启动与构建入口，再从一份最小输入跟踪到输出：入口参数、配置加载、解析函数、处理函数、存储接口。用调用关系定位职责，而不是从第一行读到最后一行。记录依赖、线程边界、数据模式和失败处理，再用测试确认你的理解。阅读开源代码还要识别许可证，技术可读不等于可以任意复制发布。

英文文档先抓适用版本、前置条件、输入、返回值和异常，再读例子。`may`、`must`、`undefined`、`deprecated` 等词有不同约束含义，不能凭 API 名称猜契约。遇到名词先查官方定义，团队会议中区分“已观察”“推测”和“待验证”，比迅速给出不确定答案更有用。

## Issue → Change → Review

Issue 提供环境、最小复现、实际行为、期望行为和影响。实现前描述修改边界与验收：例如“分两次输入同一 TCP 帧，解析结果与一次输入一致；超长帧被拒绝且缓冲有界”。这能让审查者判断变更是否解决原问题。分支应保持可运行的小提交，避免在同一 PR 中混入大面积重命名和无关格式化。

Code Review 依次看契约、错误路径、资源生命周期、并发和验证证据，再看局部风格。审查意见应解释失败情景，作者回复应说明改动或保留理由。冲突解决后重新验证，不要假定合并前测试覆盖合并结果。大型变更先提出设计文档，必要时将可独立验证的步骤拆开。

## A Complete Small Review Example

Issue #12（本地演练，不对应外部仓库）记录：Python 3.12中空输入mean([])除零，期望抛ValueError，非空[2,4,6]返回4。任务分支fix/empty-mean先增加空列表测试，运行观察失败，再在函数入口检查if not values: raise ValueError("empty input")，保留原非空计算。测试同时覆盖[]、[4]、[2,4,6]，防止把所有输入都改成拒绝。

提交说明可写“Reject empty samples before division”。PR描述说明空输入由ZeroDivisionError变为接口约定的ValueError，并附三种输入的实际结果。审查者检查是否误拒绝合法单样本、调用方是否依赖旧异常；作者按意见更新docstring和测试，重跑后再合并。本例只展示Issue→修改→测试→PR的证据链，没有创建或推送真实GitHub内容。

## API & Technical Documentation

Application Programming Interface（API）文档应包含参数类型、单位、空输入、异常、所有权和线程安全。下面是完整可运行的微型例子；docstring 的重点是行为边界。

```python
from math import isfinite
def celsius_to_kelvin(value: float) -> float:
    """Accept built-in int/float except bool; TypeError for type, ValueError for range."""
    if type(value) not in (int, float):
        raise TypeError("built-in real number required")
    if not isfinite(value) or value < -273.15:
        raise ValueError("invalid temperature")
    return value + 273.15
assert abs(celsius_to_kelvin(0) - 273.15) < 1e-12
```

类型提示没有承诺接受任意对象；若外部输入是 JSON 字符串，应在输入边界显式解析与验证。README 面向首次使用者，设计文档解释取舍，API 文档说明调用契约，运行手册说明故障诊断；不要让一种文档承担所有目的。

## Research Meetings & Handoff

技术汇报按问题、证据、原因假设、变更、验证和剩余风险推进。例如：“The parser rejected 12 frames after reconnect. The saved bytes show an incomplete previous session. Clearing the session buffer passed all split-boundary cases.” 随后展示可复查的输入和测试，而不只说“应该修好了”。对于未经证实的原因，使用 “We suspect …; the next test is …” 明确推断状态。

交接包含代码基线、运行命令、模拟数据、结果、已知限制和回滚方法。提交凭证、内部数据或未经许可日志会破坏团队信任，见 [数据完整性与工程安全](03-data-integrity-security.md)。完成 [P1——科学数据分析工具](../projects/p1-scientific-data-analysis.md) 后，可以用它的验收记录练习一次模拟 PR 审查。

## Sources

- [Google 代码审查指南](https://google.github.io/eng-practices/review/)：审查范围和沟通。
- [GitHub 拉取请求文档](https://docs.github.com/en/pull-requests)：协作机制。
- [Python 文档字符串约定](https://peps.python.org/pep-0257/)：接口文档约定。

## Learning Connections

[Domain Overview](index.md) · [Previous: Reproducible Scientific Computing](01-reproducible-computing.md) · [Next: Data Integrity & Engineering Security](03-data-integrity-security.md)
