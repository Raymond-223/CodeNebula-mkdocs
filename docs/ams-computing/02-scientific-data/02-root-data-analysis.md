---
title: ROOT & Scientific Data Ecosystem
---

# ROOT & Scientific Data Ecosystem

## Introduction

若事件文件有一百个字段，而分析只需其中两个，逐行读取全部字段会浪费 I/O。ROOT 是源于 CERN 的科学数据处理框架，支持对象持久化、列式事件数据、直方图和拟合等工作。本章采用 ROOT 6 与 uproot 5 的概念和接口，不据此推断 AMS 当前使用的格式或版本。

## Trace One Entry Through a Tree

前置是 Python 科学计算工具栈：先理解数组、dtype、布尔索引，再阅读本篇。`TFile` 可类比带目录和命名对象的容器；`TTree` 是事件表；`TBranch` 是字段的数据组织；Entry 是树中的条目编号。这个类比帮助入门，但树中还可能存在变长数组和对象，不能把所有 ROOT 数据都当成规则 DataFrame。

![文件、树、分支和条目之间的关系](../assets/diagrams/root-tree.svg)

正文示例写入四条 Entry。Entry 0 是 `value=1, quality=1`；Entry 1 是 `2,0`；Entry 2 和 3 是 `3,1`、`4,1`。读取两条 Branch 后得到两条等长 NumPy 数组，质量比较得到 `[True,False,True,True]`，再按同一掩码选择数值，结果为 `[1,3,4]`，均值为 $8/3$。这是模式 → 列读取 → 掩码 → 统计的完整数据路径。

列式存储使程序可以只请求 `value` 和 `quality`，而不取其他大量字段。磁盘仍按分支的数据块解压，不保证只为最终通过的三条记录读取三个浮点数。多文件用 TChain 或 uproot 迭代时，还要核对每份文件的树名、类型和单位；一个文件缺字段应形成明确错误，不能静默用零补齐。实际文件若含自定义类，uproot 支持范围还需单独验证。

## Files, Trees & Branches

`TFile` 是 ROOT 文件接口，可以容纳多个带名字的对象。`TTree` 按条目（Entry）组织数据，`TBranch` 将一个字段或相关字段分开存储；逻辑上一行是一个事件，物理上同一分支可按块压缩。只读需要的分支减少读取和解压开销，但具体收益依赖缓存、分支布局和数据选择率，并非每次筛选都能避免读取未通过事件的数据。

`TChain` 在逻辑上连接多份兼容 TTree，让分析跨文件运行；文件之间模式不一致不能靠拼接自动修复。`TH1` 和 `TH2` 分别组织一维、二维分箱计数。PyROOT 将 ROOT 的 C++ 对象与接口提供给 Python，适合完整 ROOT 功能；uproot 在 Python 生态读写 ROOT 数据而不依赖完整 ROOT 运行时，不能代替全部 C++ 类、GUI 和自定义流式对象。

## Histogram Mechanism

给定边界 $b_0<\cdots<b_m$，第 $j$ 个箱的计数是

$$
h_j=\sum_{i=1}^{n}\mathbf{1}(b_j\le x_i<b_{j+1}).
$$

$x_i$ 是第 $i$ 个样本，$n$ 是样本量，指示函数在条件成立时取 1。边界归属必须查实现：NumPy 的最后一个箱包含右端点，而 ROOT 将等于上界的值放入 overflow。对样本 `[1,2,3,4]`，NumPy 边界 `[0,2,4]` 的计数为 `[1,3]`；不能无检查地把两个系统的边缘箱比较。

在总事件数自身服从泊松、事件独立进入各箱的模型下，各箱可视为独立泊松；固定总样本数时，各箱计数服从多项模型，箱间协方差为负，不能一概称独立。无权泊松计数常用 $\sqrt{h_j}$ 作为计数标准差估计，小计数时区间并不对称；独立泊松事件且每条事件权重视为已定的情况下，加权直方图一般累积 $\sum w_i$ 和 $\sum w_i^2$，不能继续使用 $\sqrt{\sum w_i}$；相关事件、数据依赖权重及总权重归一化还需另外传播协方差。概率密度归一化还要除以总权重及箱宽，柱高之和本身不一定为 1。

## Complete Worked Example

以下自包含示例先写入模拟 TTree，再重新读取、筛选并输出计数文件。显式调用 `mktree` 避免依赖不同 uproot 版本的默认写出对象类型。运行位置应为可写工作目录。

```python
import json
from pathlib import Path
import numpy as np
import uproot
with uproot.recreate("simulated.root") as f:
    f.mktree("events", {"value": "float64", "quality": "int32"})
    f["events"].extend({"value": np.array([1., 2., 3., 4.]),
                        "quality": np.array([1, 0, 1, 1], dtype="i4")})
with uproot.open("simulated.root") as f:
    a = f["events"].arrays(["value", "quality"], library="np")
selected = a["value"][a["quality"] == 1]
counts, edges = np.histogram(selected, bins=[0, 2, 5])
underflow = int((selected < edges[0]).sum())
overflow = int((selected > edges[-1]).sum())
assert underflow == overflow == 0
np.savetxt("histogram.csv", np.c_[edges[:-1], edges[1:], counts],
           delimiter=",", header="left_edge,right_edge,count", comments="")
metadata = {"unit":"Celsius", "selection":"quality == 1",
            "bin_rule":"[left,right), last bin includes right edge",
            "underflow":underflow, "overflow":overflow, "source":"simulated.root"}
Path("histogram.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
print(selected.mean(), counts.tolist())
```

输出均值 `2.6666666666666665`、箱计数 `[1,2]`，CSV两行为(0,2,1)和(2,5,2)，不等宽分箱也可完整恢复。教学value单位为Celsius，筛选quality==1，NumPy箱左闭右开而最后一箱含右端点；程序将这些信息实际写入histogram.json。Underflow Bin收纳下界以下，Overflow Bin收纳上界之外的样本；本例的underflow/overflow也保存到该清单，不把NumPy丢弃的范围外样本悄悄归零。这完成了写入、读取、字段选择、事件筛选、统计与导出；画图可以直接使用下一篇的大数组处理流程。只需 ROOT 生态时可用 PyROOT 的 `TFile.Open`、`Get` 获取树和对象，但要理解文件关闭后的对象所有权，不要依赖已失效对象。

## Fixed Arrays, Jagged Arrays & Missing Values

普通二维数组要求每一行长度相同，形状可能是 `(3,2)`。下方探查例子中的samples每条长度分别为2、0、1，称为变长数组或 Jagged Array；它不能无说明地转成规则二维 float 数组。Awkward Array 保留每条Entry的边界，`ak.num(samples)` 可取得每条长度。空列表表示这条记录有零个样本，不自动等于整条数据缺失；None 则可表达缺失，两者分析含义不同。

按Entry做质量筛选时，要让同一掩码作用于温度和samples，以保持事件对齐。若将所有samples扁平化后画图，统计单位已经从“每个事件”变成“每个子样本”，记录多的事件权重会更大；必须在报告里说明选择。只需温度时不要读取大变长分支。


## Inspect an Unfamiliar File Before Writing an Analysis

初次学习优先在独立 Python 3.12 环境安装 `python -m pip install "uproot>=5,<6" "awkward>=2,<3" numpy matplotlib`，用 `python -c "import uproot; print(uproot.__version__)"` 确认安装落在当前解释器。需要原生 C++ ROOT 或 PyROOT 时，按 [ROOT 官方安装说明](https://root.cern/install/)选择平台、编译器和包管理方式；不要把安装 uproot 误认为已安装完整 ROOT。以下代码只需要 uproot，不要求运行原生 ROOT。

面对真实陌生文件的第一步是检查对象，而非猜测 `events` 一定存在：`classnames()` 列出对象名称及类别；选定 TTree 后用 `show()` 看分支、类型与解释，`num_entries` 看条目数。ROOT 的 `name;1` 表示带版本周期的对象键，不是数组下标。根据模式文档确认单位与质量标志后，再选择必要分支；不知道字段含义时应停下询问数据提供者。

此处value/quality是统一模型的列投影；额外samples仅用于展示变长数据结构，不是将完整遥测改名。以下自包含例子先生成两份“未知结构探查练习”文件。生成器的内部名字已知，但探查部分不依赖写死的树名，而是从对象清单发现树；实际有多棵树时必须逐个检查，不能自动把第一棵当目标。

```python
import awkward as ak
import numpy as np
import uproot
for path in ("inspect-a.root", "inspect-b.root"):
    with uproot.recreate(path) as file:
        tree = file.mktree("telemetry", {"value": "float64",
                            "quality": "int32", "samples": "var * float64"})
        tree.extend({"value": np.array([21.5, 22., 99.]),
                     "quality": np.array([1, 1, 0], dtype="i4"),
                     "samples": ak.Array([[1., 2.], [], [3.]])})
with uproot.open("inspect-a.root") as file:
    classes = file.classnames()
    print(classes)
    names = [name for name, kind in classes.items() if kind == "TTree"]
    assert len(names) == 1, "select the intended tree after inspection"
    tree_name = names[0].split(";")[0]
    tree = file[tree_name]
    tree.show()
    print("entries:", tree.num_entries, "branches:", tree.keys())
    assert {"value", "quality", "samples"} <= set(tree.keys())
    arrays = tree.arrays(["value", "quality", "samples"], library="ak")
selected = arrays[arrays["quality"] == 1]
assert ak.to_list(selected["samples"]) == [[1., 2.], []]
temperature = ak.to_numpy(selected["value"])
counts, edges = np.histogram(temperature, bins=[20, 22, 24])
assert counts.tolist() == [1, 1]
total = 0
sources = [f"{path}:{tree_name}" for path in ("inspect-a.root", "inspect-b.root")]
for block in uproot.iterate(sources, expressions=["value", "quality"],
                            step_size=2, library="np"):
    total += int((block["quality"] == 1).sum())
assert total == 4
print("inspected, selected, histogrammed, streamed:", total)
```

按观察顺序阅读输出：先看到 TTree 名称，再看到温度、质量、变长 samples 及可能由写入器生成的计数分支；条目数为3，不是所有分支元素数量的总和。随后质量掩码保留前两条，温度分箱得到 `[1,1]`。多个文件按同一模式逐块读取，累计有效条目为4。`step_size=2` 只是为了观察分块；真实场景按字节预算或测量调整，并检查每份文件的模式是否兼容。

## Inspect the Actual Structure and Ownership

探查例子打印的对象清单包含telemetry;1:TTree；num_entries=3，samples的结构为3条变长float列表，内容[[1.0,2.0],[],[3.0]]，按quality筛选后是[[1.0,2.0],[]]。计数分支nsamples可由写入器生成，它不增加Entry数。

在原生ROOT/PyROOT中，文件目录常拥有从中读取的直方图，关闭文件可能销毁它。若要在关闭文件后继续使用TH1，按ROOT接口显式SetDirectory(0)脱离目录，并明确后续所有者；TTree还可能依赖文件按需读取，不能据此声称所有树都已独立。uproot中已物化的NumPy/Awkward数组可在关闭文件后继续分析，而延迟读取的树句柄仍需要开放文件。

## Choose the Interface by the Required Capability

原生 C++ ROOT 提供框架和C++接口；PyROOT让Python调用ROOT对象，保留相关原生功能及对象所有权问题；uproot侧重Python中的文件读写并自然衔接NumPy/Awkward。三者不是三种互不兼容的“.root文件格式”，也不能假定uproot支持任意自定义C++类。遇到读取失败先看对象类型、版本和异常，再确认目标工具支持范围，不通过改扩展名解决。

自查路线是：拿到文件 → 列对象 → 选树 → 核对类型、条目与单位 → 小量读取 → 手工核对筛选 → 固定分箱 → 分块跨文件。能独立完成这条路线，才算从“跑通预设例子”进入“探索一份陌生数据”。

## Engineering Applications & Limitations

先查看文件对象名、分支类型、条目数和单位，再写筛选表达式；不能根据 `.root` 扩展名猜树名。大数据使用分块迭代，并固定分箱边界，见 [大规模数据处理与可视化](05-large-scale-data-processing.md)。新格式和版本差异需要用目标环境重新验证，本章的模拟 TTree 不能证明某个真实文件可读。完成后应能解释为什么筛选 1% 的事件仍可能扫描大量输入。

## Sources

- [ROOT 树结构文档](https://root.cern/manual/trees/)：TTree、分支及 TChain。
- [ROOT 直方图文档](https://root.cern/manual/histograms/)：TH1/TH2、分箱和权重。
- [ROOT 的 Python 接口文档](https://root.cern/manual/python/)：PyROOT。
- [uproot 使用指南](https://uproot.readthedocs.io/en/stable/basic.html)：读写与迭代接口。

## Learning Connections

[Domain Overview](index.md) · [Previous: Python Scientific Stack](03-python-scientific-stack.md) · [Next: Statistical Analysis & Uncertainty](04-statistical-analysis.md)
