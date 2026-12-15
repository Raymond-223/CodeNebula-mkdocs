---
title: Reproducible Scientific Computing
---

# Reproducible Scientific Computing

## Introduction

同一个脚本一周后得到不同结果时，只有源代码远远不够。Reproducibility 在本知识库指给定数据、代码、环境和配置后重新得到约定容差内的结果；不同学科对 reproducibility 与 replicability 的用词可能不同，应在团队内先统一定义。

## Run Identity & Provenance

一次分析可以表示为 $Y=F(D,C,E,\theta,s)$：$D$ 是输入数据，$C$ 是代码版本，$E$ 是依赖与平台环境，$\theta$ 是参数，$s$ 是随机状态。这个关系是工作流模型而非统计定理；任何变量未固定，都可能使结果改变。模拟数据中随机种子相同仍不能保证跨所有库版本、硬件和并行实现逐位相同。

数据版本不能只靠文件名 `final2.csv`，应保存不可变输入清单、长度和哈希；大文件不一定适合直接进 Git，可采用受控对象存储或数据版本工具。代码使用提交标识，并记录是否有未提交修改。环境既包含 Python 包，也包含编译器、操作系统、原生库和必要驱动。配置应是可校验文件，关键参数和默认值都写入有效配置快照。

## Deterministic Simulation Example

```python
import hashlib, json
from pathlib import Path
import numpy as np
seed = 2027
rng = np.random.default_rng(seed)
data = rng.normal(20, 1, size=100).astype("<f8")
Path("simulated.bin").write_bytes(data.tobytes())
report = {"seed": seed, "n": data.size, "mean": float(data.mean()),
          "sha256": hashlib.sha256(data.tobytes()).hexdigest(),
          "numpy": np.__version__}
Path("run.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
```

在同一已验证环境反复运行应得到相同输入字节及报告。显式小端 dtype 固定数据编码；实际实验记录还要加入代码提交、配置哈希和命令。不要让随机数生成器在函数内部无说明地反复重新设种子，这会意外生成重复段。

## Pipeline & Experiment Records

把过程分成获取、验证、清洗、分析和导出，每一步有输入清单、输出清单和退出状态。清洗规则变化必须产生新派生版本，而非覆盖原始数据。失败输出先隔离为临时产物，只有验证成功后才进入最终结果目录。缓存键要包含数据、代码和配置的影响因素，否则命中缓存可能是在复用过时结果。

Notebook 适合探索和解释，但隐藏状态、乱序单元和手工修改不适合正式批量流水线。稳定逻辑提取为模块及入口脚本，Notebook 从头执行仅消费已定义函数和结果。实验记录应记研究问题、选择依据、排除规则、运行环境及已知限制，不能只保存漂亮图像。

## Reproduce a Small Analysis From Input to Manifest

不开发完整 P1，也能走通一次最小证据链。下面程序的fixture准备部分创建明确标为模拟的CSV，run分析部分只读取并计算均值，同时保存输入哈希、参数、解释器版本和结果。第二次执行前校验输入哈希，避免把“代码一样”误当成“输入一样”。例子在当前可写目录生成文件，应在临时学习目录执行。

```python
import csv, hashlib, json, platform
from io import StringIO
from pathlib import Path
source = Path("reproduce-input.csv")
source.write_text("value\n2\n4\n6\n", encoding="utf-8")
config = {"minimum": 0, "schema": 1}
def run():
    raw = source.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    values = [float(row["value"]) for row in csv.DictReader(StringIO(raw.decode("utf-8")))]
    selected = [x for x in values if x >= config["minimum"]]
    if not selected:
        raise ValueError("empty selection")
    return {"input_sha256": digest, "config": config,
            "python": platform.python_version(), "n": len(selected),
            "mean": sum(selected) / len(selected)}
first = run()
Path("reproduce-report.json").write_text(json.dumps(first, sort_keys=True), encoding="utf-8")
assert run() == json.loads(Path("reproduce-report.json").read_text(encoding="utf-8"))
assert first["n"] == 3 and first["mean"] == 4
source.write_text("value\n2\n4\n8\n", encoding="utf-8")
assert run()["input_sha256"] != first["input_sha256"]
print("identical input reproduced; changed input detected")
```

先写固定输入，再由 `run` 读入，而不是直接对代码中的列表统计，才能验证文件入口。报告把配置与结果一起保存；排序JSON键只方便稳定比较，不会自动证明数值正确。末尾把6改为8后，即使记录数不变，哈希也不同。这说明复现验证必须在计算之前或比对时检查输入身份，不能只看图长得相似。

正式交接还要记录代码提交、未提交差异、依赖快照、命令和数值容差，并由另一个干净环境重跑。本例不宣称构成完整的数据版本管理系统，也不把临时文件覆盖方式用于原始科研数据。交付examples/reproducible/generate.py只生成模拟输入，analyze.py只读取指定输入，同一份raw用于哈希与分析；测试确认分析不会覆盖输入。正文单块为便于独立运行保留fixture准备，正式入口严格分开；P1仍为任务书。

## Record Enough to Rebuild the Environment

依赖文件是声明，不是把库直接放进仓库。向新虚拟环境执行 `python -m pip install -r requirements.txt`，再用该环境的解释器运行入口；精确版本用`==`，范围表示支持区间。复现已验证环境时可另存 `python -m pip freeze` 的快照，区分直接依赖和完整安装状态，并记录Python及原生库版本。平台差异仍可能需要额外系统依赖。

代码身份可记录 `git rev-parse HEAD`；`git status --porcelain`若非空，还必须保存或提交未提交的变更。仅有commit不能代表工作树实际执行内容，未跟踪文件也可能影响结果。交接者先校验输入哈希，在干净目录与独立环境执行README命令，再按规定容差比较结果，不能只复用作者机器的缓存。

随机误差来自抽样波动，增加有效独立样本可能缩小均值不确定性；数值误差来自有限精度与算法近似，应靠精度、稳定算法和容差管理；系统性误差如单位或校准偏差，不会因多采样自动消失。固定随机种子主要固定模拟抽样路径，不能同时消除后两类误差。

## Save the Actual Code State and Compare by Contract

Manifest（运行清单）将输入、代码、环境和输出身份关联，而不只是文件名列表。记录commit后执行`git diff --binary HEAD > run-worktree.patch`保存已跟踪文件的暂存与未暂存差异，再用`git ls-files --others --exclude-standard`列出未跟踪文件，逐个审核并归档本次运行必需文件；patch并不自动包含它们，也不能把凭证归档进去。

Lockfile（依赖锁定文件）固定解析后的依赖版本，某些工具还固定源与哈希；requirements的兼容范围不是锁。本版另提供实际环境快照，平台/解释器写在旁边，不能承诺跨平台逐字节重建。Exact Equality用于记录数、键和确定性字节；Tolerance Equality用于有误差预算的浮点结果，例如abs(a-b)<=atol+rtol*abs(b)。容差必须在看结果之前按尺度规定，不能为通过测试任意放宽。

## Acceptance & Limitations

复现验收由另一干净环境执行 README 命令，校验输入哈希，比较计数、统计量和结果容差。比如样本数必须完全相同，浮点均值允许绝对误差 $10^{-10}$，图像只核对数据和图例而非随字体改变的像素哈希；这个容差是例子，真实分析需按数值尺度确定。

并行浮点归并可能改变低位结果，系统性差异则应追查依赖、单位、筛选和随机算法，不能一概归为浮点误差。结合 [工程工具链](../01-foundations/04-engineering-toolchain.md) 固定软件验证，用 [数据完整性与工程安全](03-data-integrity-security.md) 保证数据链完整。自查：仅提供一个 random seed，别人还缺什么？

## Sources

- [NumPy 随机流兼容性文档](https://numpy.org/doc/stable/reference/random/compatibility.html)：随机流与版本兼容边界。
- [The Turing Way 可复现研究指南](https://book.the-turing-way.org/reproducible-research/reproducible-research)：科研流程实践。
- [Python 可重复安装指南](https://pip.pypa.io/en/stable/topics/repeatable-installs/)：可重复安装。

## Learning Connections

[Domain Overview](index.md) · [Previous: FPGA Fundamentals for Software Engineers](../04-daq-hardware-interface/04-fpga-fundamentals.md) · [Next: Scientific Software Collaboration](02-scientific-software-collaboration.md)
