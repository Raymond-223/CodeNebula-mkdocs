---
title: Statistical Analysis & Uncertainty
---

# Statistical Analysis & Uncertainty

## Introduction

两次测量均值相差 0.2，究竟是稳定变化还是随机波动？回答需要同时说明样本、模型和不确定性。本章只保留分析监控与模拟实验数据所需的统计链条；公式属于给定条件下的推断，不能把数值精确误认为模型正确。

## Descriptive Statistics & Sampling

总体均值和方差通常未知，样本估计为

$$
\bar x=\frac1n\sum_i x_i,\qquad s^2=\frac1{n-1}\sum_i(x_i-\bar x)^2.
$$

$x_i$ 为观测，$n>1$ 为数量，$s$ 是样本标准差。独立同分布且二阶矩有限时，样本均值是总体均值的无偏估计；因为估计均值消耗一个自由度，中心化偏差和的期望为 $(n-1)\sigma^2$，所以除以 $n-1$ 得到总体方差的无偏估计。它不意味着 $s$ 本身无偏。

样本 `[2,4,6]` 的均值为 4，平方偏差和为 8，样本方差为 4，标准差为 2。均值的标准误（Standard Error，SE）在独立同分布条件下估计为 $s/\sqrt n=1.155$：它描述均值估计的波动，不是单个观测的离散度。相关的连续读数不能简单按样本数开平方；应研究自相关并考虑分块估计。

## Distribution Models

正态分布 $X\sim N(\mu,\sigma^2)$ 是关于总体形状的假设，其密度为

$$
f(x)=\frac{1}{\sigma\sqrt{2\pi}}\exp\left[-\frac{(x-\mu)^2}{2\sigma^2}\right],\quad\sigma>0.
$$

$\mu$ 是中心，$\sigma$ 是尺度。若 $\mu=20,\sigma=2$，区间 `[18,22]` 的概率约 68.27%。中心极限定理描述许多条件下样本均值的近似分布，不会把原始数据自动变成正态。

泊松分布是一个计数随机变量的分布；齐次泊松过程则描述随时间增长的计数，要求不相交区间增量独立、恒定发生率，并在极短区间排除成簇发生。不是把单个“事件独立”一句话当作全部条件。在该过程下，时长t的计数参数为λ=rate*t：

$$
P(N=k)=e^{-\lambda}\lambda^k/k!,\quad k=0,1,\ldots
$$

$\lambda$ 是区间期望计数，均值和方差都为 $\lambda$。若每秒平均 4 次，零计数概率为 $e^{-4}\approx0.0183$，标准差为 2。突发流、死时间或变化的率会破坏简单泊松假设；观测到 0 也不意味着真实率和不确定性都是零。

## Why Student t Appears Before Its Critical Value

自由度表示估计中可独立变化的信息数量：n个偏差之和被样本均值约束为0，只剩n-1个独立方向。正态独立样本、总体方差未知时，用随机的样本标准差替代总体标准差，标准化均值服从Student t分布；它比标准正态尾部更厚，小自由度的临界值更大。下文使用df=n-1的0.975分位数构造双侧95%区间，这不是为任意数据自动成立的规则。小样本严重偏态、离群或相关时，t检验的精确正态结论不适用；大样本近似也需要独立性和尾部条件，不以样本量替代诊断。

## Compute an Interval From an Explicit Sample

前文 `[2,4,6]` 用于解释样本方差；$n=10,\bar x=5,s=2$ 则是另一组独立模拟统计摘要，两者没有共享样本。为了从原始数值走完整条计算链，再取独立正态模型下的教学样本 `[4,5,6,5,5]`：总和为 25，因此均值为 5；偏差为 `[-1,0,1,0,0]`，平方和为 2；除以 $n-1=4$ 得样本方差 0.5，标准差约 0.7071，标准误约 0.3162。

自由度为 4 的双侧 95% t 临界值约 2.7764，半宽为 $2.7764\times0.3162\approx0.8780$，区间约为 `[4.1220,5.8780]`。每一步都有含义：离散程度先由样本估计，均值的不确定性再按独立抽样缩小，最后用 t 分布补偿总体方差未知。若这五条是强相关连续采样，样本个数为 5 并不足以支持同样的独立信息量。

![分布离散程度、均值区间与一阶传播](../assets/diagrams/uncertainty.svg)

把重复抽样想成重复做同样测量：每次样本均值不同，构造出的区间也移动，真值则固定。覆盖率是这套方法的长期性质，不是本次数据自动给真值分配概率。学习时应先复算一个区间，再讨论置信度，而不是先记住“95%”这个标签。相关误差传播的交叉项也有相同原则：先确定随机量及依赖关系，再代入公式。

## Estimation, Confidence & Tests

独立正态样本且总体方差未知时，枢轴量 $(\bar X-\mu)/(S/\sqrt n)$ 服从自由度 $n-1$ 的 Student t 分布，因此双侧 $1-\alpha$ 置信区间为

$$
\bar x\pm t_{1-\alpha/2,n-1}\frac{s}{\sqrt n}.
$$

对 $n=10,\bar x=5,s=2,\alpha=0.05$，临界值约 2.262，区间为 `[3.569,6.431]`。95% 指按同一方法反复抽样产生的区间长期覆盖真值的比例，不是固定参数有 95% 概率处于本次固定区间。非正态小样本不能无条件套用此精确结论。

检验 $H_0:\mu=4$ 时，上述数据的统计量为 $t=1.581$，双侧 p 值约 0.148；在事先选定的 0.05 水平不拒绝 $H_0$，不能称为“证明均值等于 4”。p 值是在原假设及模型成立时，得到至少同样极端统计量的概率，不是原假设为真的概率。若进行m次相互独立、每次假阳性率α的检验，至少一次假阳性概率为1-(1-α)^m；20次、α=0.05时约64.2%。相关检验不使用这个独立公式，但仍需控制多重比较，例如事先定义检验族和Bonferroni阈值α/m，并报告效应大小和区间。

## Covariance & Least Squares

协方差估计 $s_{xy}=\sum_i(x_i-\bar x)(y_i-\bar y)/(n-1)$，相关系数 $r=s_{xy}/(s_xs_y)$ 只在标准差非零时有定义。样本 $x=[1,2,3]$、$y=[2,4,6]$ 的协方差为 2，相关为 1；共同趋势或混杂因素仍可造成高相关，不能推出因果。

线性模型 $y_i=a+bx_i+\epsilon_i$ 通过最小化 $\sum_i(y_i-a-bx_i)^2$ 得到：

$$
\hat b=\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}{\sum_i(x_i-\bar x)^2},\qquad
\hat a=\bar y-\hat b\bar x.
$$

该式来自对 $a,b$ 求偏导并令其为零，要求 $x$ 不是常数。上述样本得到斜率 2、截距 0。线性条件均值、零条件均值误差等假设决定估计解释；异方差需要合适权重或稳健标准误，$x$ 也有显著误差时普通最小二乘可能偏误。拟合后应检查残差，而非只看相关系数。

## Error Propagation

对可微函数 $z=g(\mathbf{x})$，在均值附近作一阶 Taylor 展开，得到近似

$$
\operatorname{Var}(z)\approx J\Sigma J^\mathsf{T}.
$$

$J$ 是偏导数组成的行向量，$\Sigma$ 是输入协方差矩阵；近似要求不确定性足够小且局部线性有效。这里±均表示标准不确定度（一个标准差），不是最大误差或95%区间。独立 $x=10\pm1,y=2\pm0.1$，$z=x/y=5$，偏导为 $1/y=0.5$、$-x/y^2=-2.5$，方差约 $0.25+0.0625=0.3125$，标准差约 0.559。相关输入必须保留交叉项，分母接近零时不能依赖此近似。

## Fit a Model and Inspect Its Residuals With SciPy

`curve_fit` 根据模型和数据进行非线性最小二乘，线性函数也可以用它演示。模型参数、初值、观测误差和输出协方差都有含义，不能仅把返回的两个数字当成“拟合成功”。下面固定模拟数据，已知各观测标准差为0.1，用绝对sigma明确协方差口径。

```python
import numpy as np
from scipy.optimize import curve_fit
def model(x, slope, offset):
    return slope * x + offset
x = np.arange(5, dtype=float)
y = 2 * x + 1 + np.array([.1, -.1, 0., -.1, .1])
sigma = np.full(x.shape, .1)
parameters, covariance = curve_fit(model, x, y, p0=[1., 0.],
                                   sigma=sigma, absolute_sigma=True)
residual = y - model(x, *parameters)
standard_errors = np.sqrt(np.diag(covariance))
assert np.allclose(parameters, [2., 1.], atol=1e-8)
assert np.allclose(residual, [.1, -.1, 0., -.1, .1], atol=1e-8)
assert np.isfinite(standard_errors).all()
print("slope, offset:", parameters, "SE:", standard_errors)
print("chi2:", np.sum((residual / sigma) ** 2), "dof:", len(x) - len(parameters))
```

模型斜率是“x每增1时y增加多少”，offset是x=0处的截距。五个点估计两个参数，残差自由度为3，归一化残差平方和为4。本次SE约为[0.0316228,0.0774597]，分别是斜率和截距估计的标准误，不是单次观测的误差条。参数协方差要求误差模型正确、参数可辨识、局部线性近似合理；本例sigma表示独立观测标准差，若观测相关应提供合适协方差而非只给对角权重。对本例线性模型，条件更容易检查。若保留默认 `absolute_sigma=False`，返回协方差会按残差尺度重标，含义不同。

实际数据还应画残差随x变化，寻找系统性弯曲、相关性或方差变化；小残差不证明模型因果正确。模型不可辨识时协方差可能不可靠，初值不当也可能导致失败。不要捕获拟合异常后继续输出上一次参数。参考 [curve_fit官方说明](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.curve_fit.html)。

## Implementation & Engineering Applications

```python
import numpy as np
from scipy import stats
x = np.array([2., 4., 6.])
mean, sd = x.mean(), x.std(ddof=1)
print(mean, sd, sd / np.sqrt(x.size))
t = (5 - 4) / (2 / np.sqrt(10))
print(2 * stats.t.sf(abs(t), df=9))
```

将统计结论与数据选择、单位和拒绝计数一同输出，才能接受审查。系统性偏差不会因样本增加而消失；异常阈值也不能不经验证就假设为正态的“三倍标准差”。返回 [Python 科学计算工具栈](03-python-scientific-stack.md) 实现，转到 [大规模数据处理与可视化](05-large-scale-data-processing.md) 学习可合并的统计量。

## Sources

- [NIST 统计手册](https://www.itl.nist.gov/div898/handbook/)：分布、区间、检验和回归。
- [SciPy 统计接口参考](https://docs.scipy.org/doc/scipy/reference/stats.html)：t 分布的数值计算。
- [JCGM 100 测量不确定度指南](https://www.bipm.org/en/committees/jc/jcgm/publications)：一阶不确定度传播及条件。

## Learning Connections

[Domain Overview](index.md) · [Previous: ROOT & Scientific Data Ecosystem](02-root-data-analysis.md) · [Next: Large-scale Data Processing & Visualization](05-large-scale-data-processing.md)
