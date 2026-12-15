---
title: Large-scale Data Processing & Visualization
---

# Large-scale Data Processing & Visualization

## Introduction

一亿条记录只保存一个 float64 字段也需约 800 MB；读表对象、索引和中间副本还会增加峰值。可扩展处理首先控制驻留数据量，再优化计算。本章讨论有限文件的 Batch Processing 与持续输入的 Streaming Processing 如何共享一套有界流水线。

## From Batch Files to Unbounded Streams

批处理面对有限输入：文件结束后，计数可以封账，排序可以看到所有记录。流处理面对持续输入：没有文件结束这一自然边界，必须自己规定何时产生结果、迟到多久仍修正结果、何时释放状态。窗口就是把无限输入划为可管理范围的规则，例如按设备事件时间每十秒一窗，采用左闭右开 `[0,10)`、`[10,20)`。

看一条具体时间线：事件 A 在设备时刻 8 s 产生、接收时刻 9 s 到达；B 在 12 s 产生、13 s 到达；C 在 9 s 产生、15 s 才到达。若按到达时间分组，C 会进入第二窗；按事件时间分组，它属于第一窗。区别并非哪个更正确，而是问题不同：前者衡量服务负荷，后者描述设备发生了什么。

Watermark（水位线）是引擎对事件时间进度的估计/约定：低于它的事件按策略被认为不再按时到达，并非物理上保证不会再来。教学策略可以选择“最大已见事件时间减 2 s”为水位线。收到 B 后水位线为 10 s，第一窗可先输出；C 随后到达时已经迟到，系统必须选择修订第一窗并增加结果版本，或送入迟到数据表。不能悄悄写到第二窗。这个策略依赖设备时钟可信，异常未来时间戳会错误推进水位线，因此要先做时间范围验证。无限等待迟到数据则会让窗口永远无法收尾。

背压与迟到是不同问题：前者是本机服务速度跟不上，后者是事件时间和接收时间错开。缓冲加大并不会修复设备时间错误。先定义窗口及结果修订规则，再结合监控并发篇规定队列上限，最后测延迟与数据年龄，才能判断系统是否真正及时。

## Chunking & Mergeable State

按块读取 $B$ 条记录，块内向量化，块间只保留计数、总和、分箱等状态，内存可由 $O(N)$ 降为 $O(B+K)$；$N$ 是总记录数，$K$ 是固定统计状态大小。时间仍需扫描输入，不能因分块就称为亚线性算法。中位数、任意精确分位数不能只合并均值；需要额外存储、外排序或明确误差的近似摘要。

全局均值应按块大小加权：$\bar x=\sum_j n_j\bar x_j/\sum_j n_j$。一个块有 2 条均值 10，另一个有 8 条均值 20，整体均值为 18，直接平均两块均值会错误得到 15。方差可维护 `(n, mean, M2)`；两块均值差 $\delta=\mu_b-\mu_a$，合并关系为

$$
M_{2}=M_{2a}+M_{2b}+\delta^2\frac{n_an_b}{n_a+n_b}.
$$

$M_2$ 是相对合并均值的平方偏差和。该式由将每个偏差拆成“相对块均值”和“块均值相对整体均值”得到，交叉项因块内偏差和为零消失。它避免大数平方后相减的严重消减；浮点归并顺序仍可能引入微小差异。

## Merge Variance Without Keeping Every Sample

块A=[1,3]的状态为(n=2,mean=2,M2=2)，块B=[5,7]为(2,6,2)。δ=4，合并n=4、mean=4、M2=2+2+16*2*2/4=20，因此样本方差20/3。只平均块方差会遗漏块均值之间的变化。

```python
import numpy as np
def state(block):
    x = np.asarray(block, dtype=float)
    if not x.size:
        return (0, 0., 0.)
    mean = float(x.mean())
    return (x.size, mean, float(np.sum((x-mean)**2)))
def merge(a, b):
    na, ma, m2a = a
    nb, mb, m2b = b
    if not na: return b
    if not nb: return a
    n, delta = na+nb, mb-ma
    return (n, ma+delta*nb/n, m2a+m2b+delta**2*na*nb/n)
a, b = state([1,3]), state([5,7])
total = merge(merge(a, state([])), b)
n, mean, m2 = total
assert total == (4,4.,20.)
variance = m2/(n-1) if n>1 else None
assert np.isclose(variance, np.var([1,3,5,7], ddof=1))
assert merge(state([]), state([])) == (0,0.,0.)
print(a, b, total, variance)
```

空块是合并单位元，n<2时不输出样本方差。真实输入先清洗有限值，块大小变化只允许预设容差内的浮点差异，不能把整数计数差异归为浮点误差。

## Close Event-time Windows With a Watermark

以下使用10秒滚动窗口，水位线为最大已见事件时间减2秒，窗口末端<=水位线时封账；晚到数据进入单独清单，不修改已封结果。按到达顺序输入8、12、9秒，得到第一窗均值20，迟到9秒被隔离。有限练习结束时才能显式收尾；真正无限流不能假装已读到EOF。

```python
windows, closed, late = {}, [], []
max_seen = float("-inf")
for event_s, value in [(8,20.),(12,22.),(9,21.)]:
    watermark = max_seen - 2
    end = (event_s//10+1)*10
    if end <= watermark:
        late.append((event_s,value)); continue
    windows.setdefault(end, []).append(value)
    max_seen = max(max_seen,event_s)
    watermark = max_seen-2
    for ready in sorted(k for k in windows if k<=watermark):
        x = windows.pop(ready)
        closed.append((ready,sum(x)/len(x)))
assert closed == [(10,20.)] and late == [(9,21.)]
assert windows == {20:[22.]}
print(closed,late,windows)
```

这个小例保存窗内值便于看过程；长时间运行需限制窗口数量及每窗状态，均值可改成sum/count，空闲设备的水位线推进也需协议。

![事件时间、到达顺序与窗口封账](../assets/diagrams/stream-windows.svg)

## Worked Example

以下独立示例用临时文件模拟分块 CSV，并输出图像。图像是频数而非概率密度，箱边界对所有块固定。

```python
from io import StringIO
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
source = StringIO("value\n1\n2\n3\n4\n5\n")
counts, edges = np.zeros(3, dtype=int), np.array([0, 2, 4, 6])
for block in pd.read_csv(source, chunksize=2):
    x = block["value"].to_numpy()
    counts += np.histogram(x[np.isfinite(x)], bins=edges)[0]
plt.stairs(counts, edges)
plt.xlabel("Simulated value (a.u.)"); plt.ylabel("Count")
plt.savefig("chunk-histogram.png"); plt.close()
```

计数为 `[1,2,2]`。真实文件改为路径即可，仍需显式 dtype、必要列与质量报告；选择块大小应测量峰值内存和吞吐，不存在通用最佳值。ROOT 输入可用 uproot 的分块迭代，避免每次把全部分支物化。

## Streaming & Visualization

无限流没有“全部读完”时刻，必须定义窗口、迟到策略和状态淘汰。事件时间窗口回答设备何时产生数据，处理时间窗口回答服务何时看到数据，两者不能混用。接收速度大于处理速度时，要回压、落盘或带计数地丢弃，见 [并发与实时数据处理](../03-monitoring-systems/03-concurrency-real-time-processing.md)。

Histogram 显示单变量分布，必须记录箱边界与归一化；Scatter Plot 显示两变量关系，大点数可用透明度、二维分箱或可重复抽样；Time Series Plot 显示时间变化，要标出单位、时区和缺口。缺测区间不应画出看似连续的连线，告警不能仅依赖图中颜色。

绘制百万点到千像素画布不会增加可读信息。分桶 min/max 能保留尖峰，均值降采样会压低短暂异常；展示用降采样数据不能替代原始分析。导出时把筛选条件、输入哈希、统计表和图像一起保存，结果表尽量采用机器可读格式。

## Draw Three Scientific Views With Matplotlib

Figure是整张画布，Axes是其上的一个绘图区，Axis管理该绘图区的一条坐标轴刻度和标签；Axes与Axis不是同一个对象。plt.subplots()一次创建Figure和Axes。接着在ax上画数据、标单位和图例，最后fig.savefig保存，plt.close释放画布。下列三个独立程序使用对象接口，不依赖上一个程序遗留的当前绘图区。

![Figure、Axes与Axis的职责](../assets/diagrams/matplotlib-anatomy.svg)

直方图看频数分布，bins决定边界；本例[20,22)有2条，[22,24]有3条，不把柱高当概率密度。

```python
import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(6,3))
ax.hist([20,21,22,22,23], bins=[20,22,24], edgecolor="black", label="5 simulated records")
ax.set(xlabel="Temperature (Celsius)", ylabel="Count", title="Simulated temperature distribution")
ax.legend(); fig.tight_layout(); fig.savefig("basic-histogram.svg"); plt.close(fig)
```

![模拟温度频数](../assets/plots/basic-histogram.svg)

散点图看两个量的对应关系；连接点会额外暗示顺序，独立观测通常用scatter。

```python
import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(6,3))
ax.scatter([1,2,3,4], [21,22,21.5,23], label="Simulated observations")
ax.set(xlabel="Load (a.u.)", ylabel="Temperature (Celsius)", title="Load and temperature")
ax.legend(); fig.tight_layout(); fig.savefig("basic-scatter.svg"); plt.close(fig)
```

![模拟负载与温度](../assets/plots/basic-scatter.svg)

时间序列按时间连线；3秒处NaN表示缺测，使线断开。这里横轴是相对模拟起点的秒，若用真实日期要标UTC或具体时区。

```python
import numpy as np
import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(6,3))
ax.plot([0,1,2,3,4,5], [21,21.5,22,np.nan,21.8,22.1], "o-", label="Simulated sensor A")
ax.set(xlabel="Time since start (s)", ylabel="Temperature (Celsius)", title="Time series with an explicit gap")
ax.legend(); fig.tight_layout(); fig.savefig("basic-timeseries.svg"); plt.close(fig)
```

![有缺测断点的模拟时间序列](../assets/plots/basic-timeseries.svg)

三图均为正文代码实际生成的SVG，数据和筛选规则可复算。文字大小依导出尺寸调整，保存位图时再指定dpi；图例解释系列，坐标轴解释量和单位，二者不能互代。

## Limitations & Self-check

增加工作进程可能让共享磁盘更慢，优化前区分 I/O、解压、计算和绘图耗时。尝试用大小不同的分块读取同一数据，计数应完全一致，浮点均值按约定容差一致。可视化的实时更新边界见 [监控界面与可视化](../03-monitoring-systems/05-monitoring-dashboard.md)，统计条件回看 [统计分析与不确定性](04-statistical-analysis.md)。

## Sources

- [Pandas CSV 读取接口文档](https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html)：chunksize、dtype 和 usecols。
- [NumPy 直方图文档](https://numpy.org/doc/stable/reference/generated/numpy.histogram.html)：边界与归一化。
- [Matplotlib 图形类型指南](https://matplotlib.org/stable/plot_types/index.html)：图形接口。

## Learning Connections

[Domain Overview](index.md) · [Previous: Statistical Analysis & Uncertainty](04-statistical-analysis.md) · [Next: Monitoring Architecture & Data Flow](../03-monitoring-systems/01-monitoring-architecture.md)
