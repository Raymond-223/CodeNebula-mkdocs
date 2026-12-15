# Changelog

CodeNebula 站点历次内容修订与审计记录。原 `REVISION_NOTES_V9~V12.md`、`AUDIT_REPORT.md`、`SOURCE_SELECTION.md` 于 2026-10-19 合并于此（完整历史见 git log）。


---

## 2026-12-15 — 并入 AMS Computing 1.0.1

- 将 AMS Computing 1.0.1（delta 覆盖包）的 34 篇文档并入 `docs/ams-computing/`，作为导航顶部的独立板块 `AMS Computing`，不改动原有 12 个 Section 与 Yau Contest。
- 原包为增量包，仅含变更后的文档与图表；KaTeX 依赖改为复用 CodeNebula 现有的离线 MathJax，标准 SVG 图示 21 张与统计图 3 张随包迁入。
- `scripts/check_docs.py` 增加对 `ams-computing/` 子站的豁免：仍校验导航覆盖、本地链接与资源存在，但不再套用 CodeNebula 的中文小标题、章节规模与密度规则；该子站自身校验规则以原包为准。
- `mkdocs build --strict`、`check_docs.py`、`check_rendered_math.py` 全部通过，共 122 个页面。


---

## v9 修订笔记

> 原文件：`REVISION_NOTES_V9.md`

### CodeNebula v9 Revision Notes

本版按“读者已完整掌握高中数学，但不默认掌握大学数学”的边界完成全站复核。

## 教学结构

- 导航和页面一级标题保持英文；一级标题以下使用中文，重要术语首次出现时附英文。
- 小标题改为知识点名称，不使用连续提问式标题。
- Yau Contest 按“定义—手算—定理—折叠证明—反例/边界—练习”组织。
- 大学层面的定理证明放入默认折叠的 `proof` 栏目；高中数学结论不重复证明。
- 全站入口明确了高中前置边界，并定义偏序与线性扩展等导航术语。

## Yau Contest

- 补齐基、维数、交换引理、秩与主元、秩－零化度、一般行列式、范数公理、反三角不等式、有限维范数等价、Heine–Borel、紧集取极值、谱定理等依赖与证明。
- 从正交投影逐步推导最小二乘、SVD、伪逆、全部最小二乘解、最小范数解和低秩逼近。
- 补齐 Jacobi、Gauss–Seidel、Richardson、迭代矩阵、谱半径判据、幂法和反幂法的条件与证明。
- 补齐完备度量空间、闭集、Banach 压缩映射定理、误差界、迭代次数、局部收敛和二维推广。
- 补齐 Newton 法局部二次收敛、重根、修正 Newton、割线法收敛阶与 Steffensen 加速的证明条件。

## 数学与工程纠错

- 修复 Markov 链平稳分布存在性证明、自环特征值、遍历条件与谱隙适用条件。
- 修复离散 CVaR、一般 CVaR 定义、条件数、Cholesky、Kalman 协方差、极几何、排队论和副本延迟等错误。
- 修复 LQR、PID、MPC、强化学习、博弈论、多智能体、仿真和分布式系统中的公式错误或过度保证。
- 把经验阈值、模型假设与数学定理分开标注；不再由一次数值算例推出一般结论。

## 验证

- `python scripts/check_docs.py`：通过。
- `python scripts/test_numeric_examples.py`：通过。
- `python -m mkdocs build --strict --site-dir site-v9`：通过。


---

## v10 修订笔记

> 原文件：`REVISION_NOTES_V10.md`

### CodeNebula v10 Revision Notes

本轮以 v9 全站审查清单和补充审查报告为修复基线，默认读者已经掌握高中及以前知识。

## 数学与证明

- 修正谱定理、宽矩阵 SVD、有限差分、吸收 Markov 链、条件协方差、梯度下降与约束优化中的公式或条件错误。
- 在谱定理之前补入 Gram–Schmidt，引导依赖不再倒置。
- 补充策略梯度、Bellman 压缩性、策略改进、Nash 存在性条件、Minimax、QMIX、A*、向量时钟、CBF 与 CVaR 等证明折叠。
- 明确活跃约束可以对应零乘子、乘子不唯一不等于约束冗余、无界可行域不等于目标无下界。
- 统一概率章节的子节编号，并补足相关系数、条件协方差和噪声均值的适用条件。

## 强化学习、博弈论与多智能体

- 修正两状态 MDP 的最优动作价值和策略梯度中的时间折扣因子。
- 删除动作熵等同于可观测性、零信念永不恢复、固定 GAE 方差公式等错误说法。
- 区分占用度量比与策略概率比、普通 IS 与 WIS，并修正 CMDP 弱／强对偶和互补松弛的表述。
- 删除 COMA 的虚构非负贡献权重分解，改回反事实优势定义并证明动作无关基线项期望为零。
- 修正最佳响应多值与均衡数量、零和支撑集条件、安全策略取等条件及收益仿射变换。

## 控制、机器人与感知

- 修正单位反馈传递函数、虚轴 Jordan 块稳定性、PID 系统型别和 MPC 终端条件。
- 修正点云局部特征值分类、四元数归一化与物理漂移、Pure Pursuit 稳态误差的过度概括。
- 补充二维 Newton 线性方程求解示例，强调数值实现不显式求逆。
- 修正基础矩阵 RANSAC 的最小样本数；ORB 示例补齐图像读取、空描述子、KNN 长度、匹配数和求解失败检查。
- 修复多模态时间对齐在 LiDAR 样本为空时抛异常的问题。

## 安全、分布式与 Sim2Real

- 修正风险预算、CVaR 尾部方向、人工审核熵阈值与容量公式、责任空档概率和多数派失败概率。
- 删除无依据的迟滞切换频率公式和通用干预率阈值，补充安全投影的非空、闭、凸条件。
- 区分链路帧、TCP 报文段、UDP 数据报和应用消息；说明业务副作用与去重记录必须原子提交。
- 修正跨节点本地时钟直接相减、强一致读通用延迟下界、射线—平面交点符号、对抗式域随机化目标方向和实时因子定义。

## 两轮复查

第一轮：逐条回归已知错误模式，并运行文档结构检查、数值例子回归和严格构建。

第二轮：重新扫描全部 88 个 Markdown 页面，检查一级标题语言、数学块闭合、旧公式残留、代码边界条件和跨页表述；修复新发现问题后再次运行全部检查。

最终结果：`scripts/check_docs.py`、`scripts/test_numeric_examples.py` 与 `mkdocs build --strict` 均通过。


---

## v11 修订说明（2026-10-14）

> 原文件：`REVISION_NOTES_V11.md`

### 2026-10-14 修订说明

## 图片与页面

- 正交投影：按正交单位方向计算垂足和残差，直角标记与实际几何一致。
- Newton：使用真实函数 f(x)=x²−2、当前点 x=2 和切线 y=4x−6，下一步为 x=1.5。
- SVD：圆 → 正交变换后的圆 → 轴向伸缩椭圆 → 输出正交变换后的椭圆，逐步跟踪同一向量。
- 谱半径：使用单位圆内的实际特征值和由 B=[[0.5,3],[0,0.5]] 计算的误差曲线，展示瞬态增长后衰减。
- 闭环控制：补上比较节点、负号、传感器与返回反馈路径。
- 优化曲线：错开 E、c95、W 三个重叠标签。
- SVG 箭头使用固定尺寸，避免较粗线条把短连接线的箭头放大；补上中文字体回退。
- 规范 display math 分隔符、空行、列表缩进和图注 Markdown。
- 调整样式加载顺序，修复代码裁剪和标题文本显示；长公式、表格、窄屏 SVG 在自身区域滚动。
- MathJax 启动和站内导航按序执行，只处理未渲染公式；移除旧页面的数学记录，避免重复处理辅助 MathML。

## 丘赛真题

Worked Problems 的导航、H1 和上/下一章链接已改为「丘赛真题」，保留原网址 06-stage-one-workbook，避免破坏已有链接。

从官方 2010–2026 历年笔试真题包中精选 16 组应用与计算数学题目或小问，覆盖 2012、2014、2015、2017、2018、2022、2023、2024、2025、2026。每题有原题号、原卷页码链接、先修章节、中文题意、完整折叠解答；10 份未经修改的原卷 PDF 位于 docs/assets/yau-papers/。

解答为本站推导。2023 幂法题和 2017 Steffensen 题的条件缺口已明确说明并给出反例；精选题单不宣称穷尽全部可做真题。

## 验证

- 原有文档检查和数值例题回归通过。
- 真题专项数值/符号回归通过：谱半径、增广矩阵谱、秩一更新、投影误差、三阶与 Steffensen 展开。
- MkDocs 严格构建通过；全部 88 页无残留 display math 分隔符或裸露 begin/end 环境。
- Stage 1 八页浏览器检查：所有数学容器均已渲染，无 MathJax 错误或重复嵌套容器。
- 65 张 SVG 的可见文字边界与文字重叠检查完成，发现的优化图标签与谱半径图轴标签重叠已修复。
- 桌面及 390px 窄屏检查完成，折叠解答可展开，窄屏无整页横向溢出。

## 使用

压缩包包含源码与重建的 site/。开发预览使用 mkdocs serve；静态预览可在项目根目录运行 python -m http.server 8000 --directory site，再打开 http://localhost:8000/。直接双击 HTML 不适合验证搜索与站内导航。


---

## v12 真题页修订（2026-10-15）

> 原文件：`REVISION_NOTES_V12.md`

### 2026-10-15 真题页修订

按 Stage 1 范围逐卷阅读官方 2010–2026 笔试、2012–2025 总决赛的应用与计算数学档案，共 67 份原题文件。保留 195 组题目或可独立完成的小问，重复考题按年份、赛别分别保留；只有部分小问满足条件时，只列这些小问。

真题页去除先修表、学习建议、选题说明和额外练习，仅保留原题号、中文题干、原卷链接，以及统一默认关闭的 `??? proof "答案"`。原题错误、遗漏条件或不成立的全称断言，在对应答案内部说明。

SOURCE_SELECTION.md 保存逐卷选择记录，SOURCE_PAPERS.json 保存官方档案地址、原文件及本地文件 SHA-256。2020 三份公开带密码 PDF 用文件名提供的公开密码读取并生成可直接预览的副本，两份哈希分别记录；其他原卷保持字节一致。合卷仅摘应用与计算数学部分，2010–2011 应用/概率合卷不摘概率统计题。

保留上一版所有图片、线条、箭头、图注、字体和页面数学渲染修正。题库是档案页，取消其章节篇幅上限；其余教学章节仍保持原来的篇幅校验。

验证：文档校验、原有数值回归、真题回归、来源哈希及折叠结构校验通过；MkDocs 严格构建通过；全部 88 页无裸露 display-math 分隔符；真题页 195 个答案均默认关闭，3059 个数学容器全部经站内同版本 MathJax 解析，无 TeX 错误。独立校验包括对数权正交多项式矩、松弛迭代反例、五点平流因子、最速下降能量界、GMRES 正交条件、广义三对角谱、相似剖面及圆盘恒等式。

本次浏览器自动截图未完成：桌面浏览器工具的运行环境报路径错误，独立无头浏览器启动也被沙箱阻止。因此新增长题库的检查依据为严格构建、HTML 结构检查及 MathJax 实际解析，不将它们冒充浏览器截图验收。上一版图像和窄屏浏览器检查的结果仍记录在 V11 修订说明中。

使用：压缩包包含源码、官方来源文件和重建后的 site/。在解压后的项目根目录运行 `python -m http.server 8000 --directory site`，访问 `http://localhost:8000/yau-contest/06-stage-one-workbook/` 即可阅读。


---

## 内容审计报告（Content Audit Report）

> 原文件：`AUDIT_REPORT.md`

### Content Audit Report

## Audit Scope

本轮审校覆盖全站 88 个 Markdown 页面，重点重构独立的 `Yau Contest` 专题，并复核 `Foundations / Mathematics`、`Foundations / Control Theory` 以及报告中点名的 Robotics、Machine Learning、Multi-Agent Systems、Distributed Systems 与首页统计。标题、导航、公式、证明依赖、代码示例和静态资源均纳入检查。

## V8 Corrections

针对 v7 复核报告，本轮又完成以下确定性修正：

- 修正割线法误差对数递推的斐波那契下标，并用两步映射 $G(r)=(2r+1)/(r+1)$ 的压缩性补全比值极限证明；
- 把开区间不完备的反例改为 $x_k=1/(k+1)$，确保每一项都在 $(0,1)$ 中；
- 修正严格对角占优证明和压缩映射例题中误写成逗号的乘法；
- 把最小二乘正交性检查修正为 $A^Tr=0$，并明确超定系统不必然无解；
- 修正幂法与 Richardson 练习提示，并为五道题增加“关键转化”和折叠完整解答；
- 为反幂法明确增加 $\mu\notin\sigma(A)$；
- 同步 SVD 拆分后的章节介绍，清理低秩逼近证明的编辑残留并明确完整左奇异向量基上的求和范围；
- 在线性代数定理之前补充张成、线性无关、基、维数和完整三元高斯消元；在 Taylor 与投影部分增加可独立复算的小例题；
- 将机器学习训练机制与 CNN/RNN/Attention/Transformer 拆成两章，新增两层网络反向传播、卷积、循环状态和 Attention 的数值计算；
- 收紧路径规划中的 Dijkstra 扩展范围、RRT 步长度量、目标偏置、碰撞余量、采样次数和预测视界等适用条件。

## Yau Contest Reconstruction

专题从面向零基础读者的定义和计算起步，不再采用提纲、复习清单或考试策略式写法。页面 H1 和导航保留英文；H2/H3 改为中文知识点名称，重要术语在括号内标出英文。

当前知识链为：

1. `Proof Language & Calculus`：量词、证明方法、偏导数、实数完备性、极值与介值定理、中值定理、Taylor theorem、复数与代数基本定理；
2. `Matrix Norms & Spectral Theory`：矩阵乘法、Gaussian elimination、行列式、秩－零化度、有限维范数等价、spectral theorem、Rayleigh quotient、正定性、矩阵范数、spectral radius 与 Gershgorin theorem；
3. `SVD & Least Squares`：正交投影、最佳逼近、最小二乘正规方程、SVD 的推导和手工计算；
4. `Pseudoinverse & Low-Rank Approximation`：pseudoinverse、全部最小二乘解、minimum-norm solution、条件数、正规方程稳定性与 Eckart–Young theorem；
5. `Linear Iterations & Power Method`：迭代矩阵、谱半径收敛判据、Jacobi、Gauss–Seidel、Richardson、power method 与 inverse iteration；
6. `Fixed Points & Contractions`：完备度量空间、Banach fixed-point theorem、先验和后验误差界、迭代次数与二维推广；
7. `Newton's Method & Convergence Order`：Newton 法推导、局部二次收敛、重根反例、secant method、Steffensen acceleration 与多元 Newton；
8. `Worked Problems`：十一道完整推导题和进一步练习。

原先过长的 SVD 页面已经拆分为两个连续章节。每章练习增加默认折叠的“第一步提示”，但完整解答仍放在证明栏中，避免正文退化成答案清单。

## Mathematical Rigor

主要修正包括：

- 区分存在性、唯一性、稳定性和收敛性，不再混用这些结论；
- 给出秩－零化度、基扩充、标准正交基扩充、有限维范数等价、诱导范数、谱定理、Gershgorin theorem 等结果的证明；
- 用 $C[0,1]$ 上的上确界范数与积分范数说明无限维范数不等价，并明确有限维证明依赖紧致性；
- 从 $A^TA$ 的 spectral theorem 构造 SVD，逐步推导 pseudoinverse、全部最小二乘解、唯一最小范数解和低秩逼近；
- 证明 $\rho(B)<1\iff B^k\to0$，并区分谱半径收敛和非正规矩阵的瞬态放大；
- 完整证明 Banach fixed-point theorem，区分先验与后验误差界，并在二维闭区域上验证 self-map、Jacobian norm、唯一不动点和迭代次数；
- 以 Taylor remainder 建立 Newton 法的不变邻域和局部二次收敛，补充重根、错误初值等反例；
- 把 $|g'(x)|<1$ 修正为局部吸引的充分条件，并用 $g(x)=x-x^3$ 说明它不是必要条件；
- 修正 Markov 链第二特征值的代码、全变差距离定义，以及 M/M/1 在 $\lambda=\mu$ 时的零常返结论；
- 修正四邻域网格的最大相对路径误差、RRT 复杂度表述和路径参数化的加速度公式；
- 删除通信成功率、时延阈值、丢包性能等缺少模型假设的普适数值结论；
- 把伪 CAS 示例改为带锁的进程内原子操作，并说明数据库中必须使用原子条件更新、事务或原生 CAS；
- 修正单输入单输出可控/可观模态的适用条件，并给出重特征值反例和一般 rank/PBH 判据。

## Proof and Dependency Audit

所有明确标记为定理、命题、引理或推论的证明都放在 `??? proof` 折叠栏中，并默认关闭。知识依赖按照下列方向排列：

1. 逻辑与数系 → 微积分基本定理 → Taylor 余项；
2. 线性方程组与线性空间 → 范数 → 谱理论；
3. 正交投影 → 最小二乘 → SVD → 伪逆 → 低秩逼近；
4. 谱半径 → 线性定常迭代 → 幂法与反幂法；
5. 完备性与压缩映射 → Banach theorem → 误差估计与二维推广；
6. Taylor 公式 → Newton 收敛 → 重根、割线法与 Steffensen 加速。

原先提前使用 spectral theorem、singular value、multivariate integral 与 divided-difference continuity 的位置已改写或调序。自动检查固定了关键知识的出现顺序，并检查每个定理在下一个定理或二级标题前具有非空、默认关闭的证明栏。

## Formula and Rendering Verification

Yau Contest 各页构建后的数学节点数量如下：

| Page | Math expressions | Proof blocks |
| --- | ---: | ---: |
| Proof Language & Calculus | 298 | 12 |
| Matrix Norms & Spectral Theory | 353 | 17 |
| SVD & Least Squares | 141 | 5 |
| Pseudoinverse & Low-Rank Approximation | 149 | 7 |
| Linear Iterations & Power Method | 220 | 6 |
| Fixed Points & Contractions | 225 | 7 |
| Newton's Method & Convergence Order | 252 | 6 |
| Worked Problems | 150 | 11 |
| Overview | 23 | 0 |

MathJax 3.2.2 已随项目保存在 `docs/vendor/mathjax/`，网站不再依赖外部 CDN。浏览器实测 Newton 页面生成 504 个 `mjx-container` 节点，6 个 proof 折叠栏均保持关闭；新建的 Neural Network Architectures 页面生成 122 个数学节点。在 375×844 的窄屏视口下没有页面级横向溢出，控制台无 warning 或 error。

## Automated Checks

`scripts/check_docs.py` 检查：

- 页面 H1 为英文，非通用导航标签与 H1 一致；
- H2/H3 为中文知识点名称，不使用问句式、对话式或含公式标题；
- Yau 理论章节达到最低讲解深度，定理均具有默认关闭的证明栏；
- 关键知识按依赖次序出现，综合题解答不以展开标题泄漏；
- 公式分隔符、站内链接、导航文件、图片资源和字符编码有效；
- 每个普通理论页面至多保留两个可运行演示，防止正文退化为代码堆积；
- 定向运行 Markov 示例，并回归验证网格误差、可控性反例、非正规矩阵瞬态增长和导数等于 1 的不动点反例。

`scripts/test_numeric_examples.py` 使用独立断言执行上述数值回归，运行时 warning 被视为错误。本轮又加入割线法斐波那契恒等式、最小二乘残差正交性、压缩映射迭代次数和两层网络有限差分梯度回归。

## Current Scale and Validation

- 12 个主课程 Section，另有独立 Yau Contest；
- 63 篇主课程核心章节，另有 2 篇机器学习补充页和 8 篇 Yau 内容页；
- 88 个 Markdown 页面；
- 65 张本地 SVG；
- 60 个 Python 示例；
- 72 个 proof 折叠栏，全部默认关闭。

`python scripts/check_docs.py` 与 `python -m mkdocs build --strict` 均通过。严格构建没有报告失效页面、失效锚点或 Markdown 警告。


---

## 真题逐卷筛选记录

> 原文件：`SOURCE_SELECTION.md`

### 真题逐卷筛选记录

官方范围：2010–2026 笔试；2012–2025 总决赛。仅读取 Applied / Computational 分类；合卷只摘该分类，2010–2011 合并应用/概率卷不摘概率统计题。

判断依据：仅保留可直接用 Stage 1 已讲内容完成的题目或小问：证明与一元微积分/Taylor、实有限维矩阵代数和范数、实对称谱定理、SVD/最小二乘、线性定常迭代/谱半径/幂法、压缩映射/Newton 法。严审并剔除依赖未讲的 PDE/数值格式、复正规谱理论、Krylov/Arnoldi、泛函变分、凸优化、正交多项式、FEM、渐近分析等工具的题目；复合题仅保留合格小问。重复年份赛别仍分别列出。

页面仅保留题干和默认关闭的答案，原卷缺条件/笔误在答案内说明。此文件记录审核和出处，不进入站点导航。

|原卷|入选题号或小问|
|---|---|
|2012 Applmath (Individual).pdf||
|2013 Applmath (Individual).pdf|1(a)、(b)|
|2014 Applmath (Individual and Overall).pdf|1 · Tridiagonal Matrix|
|2015 Applmath (Individual).pdf|3|
|2016 Applmath (Individual).pdf||
|2017 Applmath (Individual).pdf||
|2018 Applmath (Individual).pdf||
|2019 Applmath (Individual).pdf|1；3(a)；5|
|2020 Applmath (Individual)- set1（密码Yau-ACM20).pdf|I(1)、(2)|
|2020 Applmath (Individual)- set2（密码Yau-ACM20).pdf||
|2021  Applmath (Individual).pdf||
|2022 Applmath (Individual).pdf|II(a)、(b)|
|2023 Individual_ACM.pdf||
|2024 ACM_Individual.pdf||
|2025 ACM_Individual.pdf||
|2012 Applmath (Overall).pdf||
|2013 Applmath (Overall).pdf||
|2015 Applmath (Overall).pdf||
|2016 Applmath (Overall).pdf||
|2017 Applmath (Overall).pdf||
|2018 Applmath (Overall).pdf||
|2019 Applmath (Overall).pdf||
|2020 Applmath (Overall)（密码Yau-ACM20).pdf||
|2021 Applmath (Overall).pdf||
|2022 Applmath (Overall).pdf||
|2023 ACM (Overall).pdf||
|2024 ACM (Overall).pdf||
|2025 ACM (Overall).pdf||
|2012 Applmath (Team).pdf||
|2013 Applmath (Team).doc||
|2014 Applied (Team).pdf||
|2015 Applied (Team).pdf||
|2017 Applied (Team) (2).pdf||
|2017 Applied (Team).pdf||
|2017 Applmath (Team).pdf||
|2018 Applied (Team).pdf||
|2019 Applied (Team).pdf||
|2023 ACM GROUP (3 choose 2).pdf||
|2024 ACM (Team).pdf||
|2025 ACM (Team).pdf||
|Applied, Computational, Probability and Statistics-team.pdf||
|Applied,Computational,Probability and Statistics-individual.pdf|6(1)、(2)|
|2.AppliedMathProb-Individual-2011.pdf|2|
|6.AppliedMathProb-Team-2011.pdf||
|Applied2012individual.pdf||
|Applied2012team.pdf||
|TeamProblems2013.pdf|6|
|applied2013(individual).pdf|6|
|applied2014(individual).pdf||
|applied2014(team).pdf|5(i)、(ii)|
|applied2015-individual.pdf||
|team-applied2015.pdf|5(a)–(c)|
|2016-team.pdf||
|applied2016-individual.pdf||
|2017-team.pdf||
|applied2017-individual.pdf|4(a)、(c)、(d)|
|2018-team.pdf||
|applied2018-individual.pdf||
|AppliedMath2019-individual.pdf||
|AppliedMath2019-team.pdf|3(i)–(iii)|
|computational_and_applied_20.pdf|3；5|
|computational_and_applied_21s.pdf|4(a)、(b)|
|computational_and_applied_22s.pdf|3(a)–(d)；2|
|Computational_Applied.pdf|3(a)、(b)|
|2024 Computational_Math.pdf|1(a)、(b)|
|computational and applied math.pdf|2；4；1|
|2026 Computation.pdf|5(a)–(c)|

没有入选项的原卷也已阅读：2013 综合赛为 Sard/同伦曲线追踪，2013 团体赛为毛细上升/射击法，2017 团体流体题需要力学建模，2023 综合赛需要 Klein–Gordon 的 PDE 能量/全局理论。空缺年份/赛别按官方档案实际文件处理，没有编造试卷。

本次保留 27 组题目/小问，逐卷记录 67 份原题文件。
