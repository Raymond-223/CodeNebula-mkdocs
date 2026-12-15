---
title: P1 — Scientific Data Analysis Toolkit
---

# P1 — Scientific Data Analysis Toolkit

## Problem & Prerequisites

目标是把不完全干净的模拟记录变成有质量说明、统计结果和图表的可复现报告。先完成 [科学数据——科学计算与分析](../02-scientific-data/index.md) 和 [可复现科学计算](../05-research-engineering/01-reproducible-computing.md)。实现语言 Python 3.12，使用 NumPy、Pandas、Matplotlib；ROOT 为可选扩展，不作为第一版阻塞项。

## Architecture & Data Contract

输入适配器 → 模式验证 → 清洗与质量计数 → 筛选 → 统计 → 绘图与报告。模块建议为 `io.py`、`quality.py`、`analysis.py`、`plots.py`、`cli.py`，核心函数与命令行分离，输入目录保持只读。以下均为待实施设计。

每条记录定义 `device_id`、`session_id`、`seq`、`time_ms`、`value`、`quality`，温度单位为 Celsius，时间为 UTC Unix 毫秒。CSV 和 JSON 输入转换到同一内存模式；可选 ROOT 读取相同字段，不能把格式切换与统计逻辑绑定。原始行号作为追踪字段保留。

## Shared Identity and Quality Rules

采用[统一六字段契约](../02-scientific-data/01-scientific-data-models.md#one-telemetry-contract)，重复键按device_id/session_id/seq识别；网络重连不换数据会话，同一会话禁止32位回绕。严格JSON拒绝非标准常量与重复字段，数值解析后仍检查有限性、类型和范围，quality=0不用于普通统计；CSV字符串需先显式转换再验证。

## Implementation Stages

1. 编写固定种子数据生成器，正常数据、缺失、NaN、重复、乱序和已知注入异常分别标记；保存黄金小样本与预期质量计数。
2. 实现 CSV/JSON 读取及模式验证，先检查身份、时间和数值类型，再按明确规则隔离坏记录；报告每个阶段的输入和输出计数。
3. 实现设备、时间和质量筛选，输出样本数、均值、样本标准差和适用条件下的均值区间；空集与单样本要给明确状态。
4. 在独立训练区间估计异常基线，用可解释阈值检测，记录规则、单位和有效范围。异常候选不能自动等同物理异常。
5. 生成 Histogram、Scatter、Time Series 和机器可读统计表；图带单位、时区、箱边界，时间缺口可见。
6. 导出 Markdown 或 HTML 报告、运行清单、拒绝计数及图表。支持 `--input`、`--config`、`--output` 参数，拒绝输出路径覆盖输入。

## Acceptance Matrix

| 场景 | 输入与操作 | 验收证据 |
|---|---|---|
| 黄金统计 | 有效数值 2、4、6 | n=3、mean=4、样本 sd=2 |
| 格式等价 | 同一记录保存 CSV 与 JSON | 标准化后记录及统计相同 |
| 数据质量 | 单独注入 1 个 NaN、1 个重复、1 个坏时间 | 各原因计数与注入清单相符，互斥计数口径明确 |
| 分块一致 | 分块大小 2 与 1000 | 计数一致，浮点结果按预定容差一致 |
| 小样本边界 | 空集和单样本 | 无除零，无伪造 sd/区间，报告说明不足 |
| 复现 | 同环境、数据、配置运行两次 | 统计表一致，运行清单包含哈希与版本 |
| 异常检测 | 预留注入异常标签 | 输出混淆计数及误报，不仅展示几个命中点 |

## Deliverables & Review

交付源码、测试数据与清单、README、配置、测试报告和一次实际分析产物。报告记录清洗前后数量，避免只展示清洗后的漂亮结果。先用小样本手算，再测大文件的峰值内存；不得把整个输入读入后再声称支持分块。

本阶段状态：任务设计完成，程序、结果截图与性能记录待学习后实现。工程协作验收见 [科学软件协作](../05-research-engineering/02-scientific-software-collaboration.md)。
