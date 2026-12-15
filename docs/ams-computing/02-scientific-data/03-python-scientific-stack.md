---
title: Python Scientific Stack
---

# Python Scientific Stack

## Introduction

逐条执行 Python 循环时，解释器会反复处理对象和动态类型。NumPy 将同类型数据放入数组，由已编译循环批量计算；Pandas 在其上提供带标签的表格操作，SciPy 则提供数值算法。本章示例以 NumPy 1.26/2.x、Pandas 2.x 和 SciPy 1.x 的常用接口为范围。

## Array Layout & Broadcasting

数组的 Shape 是各轴长度，Dimension 通常指轴数 `ndim`，Dtype 决定元素编码和宽度。形状 `(1000,8)` 的 `float64` 数组有 8000 个元素，数据区为 64000 字节，不包括 Python 对象与其他开销。步幅（Stride）决定沿某轴移动一个元素跨过多少字节；转置可能只改变步幅而不复制数据。

基本切片通常返回 View，共享原始数据；高级索引和布尔筛选通常产生副本。修改 View 会改动源数组，小 View 也可能让整个大数组保持存活。需要独立快照时显式 `.copy()`，尤其是将数组交给另一个线程或跨语言接口时。

Broadcasting 从尾轴开始比较维度，相等或其中一个为 1 才可兼容。`(n,3)` 减 `(3,)` 表示每行减去同一组三个偏置，不需要先复制成 `(n,3)`；但最终结果仍可能分配大数组。`(n,1)` 加 `(1,n)` 会产生 `(n,n)`，当 $n=10^5$ 且类型为 float64 时仅结果就约 80 GB。向量化降低解释器开销，不改变这种空间复杂度。

## Inspect Strides, Views and Copies

数组元素地址可写成base+i*stride0+j*stride1。下面显式int64保证每项8字节，连续(2,3)数组跨一行24字节、跨一列8字节；转置改成(8,24)，不搬数据。view[:,1]共享原数组，copy则有自己的数据区。

```python
import numpy as np
a = np.arange(6, dtype=np.int64).reshape(2,3)
assert a.strides == (24,8) and a.T.strides == (8,24)
view = a[:,1]
copy = a[:,1].copy()
view[0] = 99
assert a.tolist() == [[0,99,2],[3,4,5]] and copy.tolist() == [1,4]
assert np.shares_memory(a, view) and not np.shares_memory(a, copy)
b = np.arange(6).reshape(2,3)
assert b.sum(axis=0).tolist() == [3,5,7]
assert b.sum(axis=1).tolist() == [3,12]
```

axis指被聚合掉的轴：axis=0沿行方向合并，留下三列；axis=1合并每行各列，留下两行。不能把axis=0简单背成“按行输出”。

![连续数组、切片和转置步幅](../assets/diagrams/numpy-memory.svg)

## Derive Broadcasting Shapes by Hand

把 `(2,3)` 的两行三通道样本减去 `(3,)` 的通道偏置。先在较短形状左侧补 1，成为 `(1,3)`；从右比较，3 与 3 相同，2 与 1 可扩展，结果是 `(2,3)`。偏置 `[1,10,100]` 因此分别作用于每一行的三个通道，不是对每一列减去某个行均值。

若要每行减去一个不同基线 `[1,2]`，直接用 `(2,)` 会在最后一轴把 3 与 2 对比而失败。把基线写成 `(2,1)` 后，尾轴 3 与 1 兼容，另一轴 2 与 2 相同，才得到 `(2,3)`。以下例子把推演落实到具体结果。

```python
import numpy as np
a = np.array([[1, 10, 100], [2, 20, 200]])
channel = np.array([1, 10, 100])
row = np.array([1, 2])[:, None]
assert (a - channel).tolist() == [[0, 0, 0], [1, 10, 100]]
assert (a - row).tolist() == [[0, 9, 99], [0, 18, 198]]
print(a.shape, channel.shape, row.shape)
```

最后一个轴不是“自动识别的通道轴”，广播只看维度长度，不认识物理含义。两个维度恰好一样长时，写错轴可能照样运行，因此测试应选择行数与列数不同的小矩阵并手算。理解这个例子后再进入 ROOT 篇，就能把 `quality == 1` 的布尔掩码理解为逐条 Entry 的选择，而非神秘筛选语法。

## Follow Rows Through Pandas Instead of Memorizing a Chain

DataFrame 是带行索引和列标签的二维表，单独选择一列通常得到一维 Series；二者都保留标签，运算可能按标签对齐。`.loc` 按标签选择，`.iloc` 按整数位置选择。它们在索引恰好是0、1、2时看起来相同，但不是同一种约定。布尔掩码则逐行决定是否保留记录，Series 掩码还要考虑索引对齐。

```python
import pandas as pd
df = pd.DataFrame({"device_id": ["A", "A", "B"],
                   "value": [20., 22., 30.]}, index=[10, 20, 30])
series = df["value"]
assert series.loc[20] == 22. and series.iloc[1] == 22.
mask = series < 25
assert mask.tolist() == [True, True, False]
good = df.loc[mask, ["device_id", "value"]]
assert good.index.tolist() == [10, 20]
groups = df.groupby("device_id")["value"]
assert groups.get_group("A").tolist() == [20., 22.]
report = groups.agg(["count", "mean"])
assert report.loc["A", "count"] == 2 and report.loc["A", "mean"] == 21.
units = pd.DataFrame({"device_id": ["A", "B"], "unit": ["Celsius", "Celsius"]})
joined = df.merge(units, on="device_id", how="left", validate="many_to_one")
assert len(joined) == 3 and joined["unit"].notna().all()
print(good.to_dict("records"), report.to_dict())
```

先看Series的标签20与位置1如何指向同一观测，再看掩码保留A的两行。`groupby` 根据设备把行分组，尚未自动得到均值；选择温度列后，`agg` 才分别对每组执行count和mean，得到A两条均值21、B一条均值30。不要把按设备分组与按时间排序混为一谈。

连接操作 `merge` 把设备元数据补到每条观测。这里多条观测对应每台设备一条单位说明，所以声明 `many_to_one`。若右表错误地出现两个A，普通连接会扩增观测行，导致重复计数；验证参数会拒绝这种不符合契约的连接。left连接保留左表全部观测，未匹配项需要质量报告，不能悄悄删除。

## Label Alignment and Nullable Values

Series相加先按标签配对；长度相同不保证位置配对。下面A只出现在左边、C只在右边，所以两者变成缺失；B=2+10=12。需要位置运算时先明确对应关系，再转成数组，不能为了消除NaN盲目丢掉标签。

```python
import numpy as np
import pandas as pd
left = pd.Series([1.,2.], index=["A","B"])
right = pd.Series([10.,20.], index=["B","C"])
result = left + right
assert result.loc["B"] == 12 and result.loc[["A","C"]].isna().all()
assert pd.isna(None) and pd.isna(np.nan) and pd.isna(pd.NA)
s = pd.Series([1,pd.NA], dtype="Int64")
assert str(s.dtype) == "Int64" and s.isna().tolist() == [False,True]
assert (s + 1).iloc[0] == 2 and pd.isna((s + 1).iloc[1])
```

None是Python空对象，NaN是浮点特殊值，pd.NA是Pandas可空类型的缺失标记。普通浮点列常把None转成NaN，可空Int64则用pd.NA保留整数类型；object列还可能混存。统一用isna检测，NaN不等于自身，pd.NA的比较结果可仍是NA，直接bool(pd.NA)会报含义不明确。缺失不等于0，也不等于质量标志0，筛选前应记录原因及数量。

![Series按标签而非位置对齐](../assets/diagrams/pandas-alignment.svg)

## Cleaning & Aggregation

缺失值可能来自设备离线、解析失败或本来没有测量，这些原因不能一律填零。Pandas 的标签对齐也与 NumPy 的位置对齐不同，两列 Series 相加会按索引匹配。数据清洗应先确认单位、时间、主键重复和缺失原因，再做聚合。

```python
import numpy as np
import pandas as pd
df = pd.DataFrame({"device_id": ["A", "A", "B", "B"],
                   "value": [1., np.nan, 3., 5.]})
good = df.loc[np.isfinite(df["value"]), ["device_id", "value"]]
report = good.groupby("device_id")["value"].agg(["count", "mean"])
print(report.to_dict())
```

结果中 A 有 1 条、均值 1，B 有 2 条、均值 4。报告还应单独写出 A 缺失 1 条，不能只展示清洗后计数。SciPy 的分布分位数与拟合应用留到统计基础之后，不在此处提前使用。

## SciPy After Statistical Foundations

数值函数不代替统计模型。完成下一篇ROOT后，继续学习统计分析中的参数、残差、协方差与自由度，再运行[完整拟合示例](04-statistical-analysis.md#fit-a-model-and-inspect-its-residuals-with-scipy)。当前只需了解SciPy提供数值算法，不提前要求读者解释拟合参数不确定性。

## Memory & Numerical Boundaries

固定宽度整数会溢出，浮点数不能精确表达所有十进制小数。`float32` 节省一半数据内存，但对大数加小量可能丢失有效数字。累加精度、输入类型和结果容差应按分析需求选择，而不是一律降精度。`df.memory_usage(deep=True)` 能估计文本等额外开销，`a.nbytes` 只计数组数据区。

处理大文件时只读必要列，按块清洗和聚合；内存映射可减少一次加载，但随机访问仍可能触发大量磁盘 I/O。不要为避免一段 Python 循环构造巨大临时张量。分块与向量化可以组合，见 [大规模数据处理与可视化](05-large-scale-data-processing.md)。

## Engineering Applications & Self-check

用小数组写出手算结果，再检查向量化版本的形状、类型、索引和缺失值行为。自查：`a[:,0]` 的修改为何会影响 `a`？两个长度相同但索引不同的 Series 为什么相加后出现 NaN？统计解释需继续阅读 [统计分析与不确定性](04-statistical-analysis.md)，快速算出一个数字不意味着它有合理含义。

## Sources

- [NumPy 广播机制文档](https://numpy.org/doc/stable/user/basics.broadcasting.html)：形状兼容规则。
- [NumPy 副本与视图文档](https://numpy.org/doc/stable/user/basics.copies.html)：共享与复制。
- [Pandas 缺失数据指南](https://pandas.pydata.org/docs/user_guide/missing_data.html)：缺失值语义。
- [SciPy 统计计算文档](https://docs.scipy.org/doc/scipy/reference/stats.html)：统计计算接口。

## Learning Connections

[Domain Overview](index.md) · [Previous: Scientific Data Formats & Data Models](01-scientific-data-models.md) · [Next: ROOT & Scientific Data Ecosystem](02-root-data-analysis.md)
