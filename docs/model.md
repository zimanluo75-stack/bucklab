# 理想 Buck 的稳态模型

分析对象是二极管续流的异步 Buck。令输入电压为 Vin，输出周期均值为 Vo，M = Vo/Vin，周期 T = 1/fs，占空比 D = ton/T，负载电流 Io ≈ Vo/R。小纹波近似允许在求电感斜率和负载电流时，把 Vo 当作周期内常数；再对电容电流积分，求一阶电压纹波。

## 1. 电感电流的各段斜率

| 区间 | 长度 | 电感电压 | 电感电流 |
| --- | --- | --- | --- |
| 开关导通 | D·T | Vin − Vo | 线性上升 |
| 二极管续流 | δ·T | −Vo | 线性下降 |
| 断续空档（仅 DCM） | (1 − D − δ)·T | 0 | 保持零 |

电感平均电压为零：

~~~text
D(Vin − Vo) − δ·Vo = 0
δ = D(1 − M)/M
~~~

若周期结束前电流始终为正，δ = 1 − D，因此 M = D。到临界时只在周期交界触零，没有有限长度的零电流空档。

## 2. CCM 和临界

~~~text
ΔIL = (Vin − Vo) D / (L·fs) = Vin·D(1 − D)/(L·fs)
IL,min = Io − ΔIL/2
IL,pk  = Io + ΔIL/2

Io = Vo/R,    IL,min = 0 at boundary
Rcrit = 2·L·fs/(1 − D)
Lcrit = R(1 − D)/(2·fs)

K = 2·L·fs/R
Kcrit = 1 − D
~~~

固定 L、fs 和 D 时，R < Rcrit（K > Kcrit）为 CCM，R > Rcrit（K < Kcrit）为 DCM。脚本使用 R 的相对容差 10⁻¹² 归并数值舍入造成的贴边点；这些点按临界解输出。

## 3. DCM：负载改变输出均值

电流从零升到 Ipk 后回落到零。令导通总占比 a = D + δ，此时 a = D/M，Ipk = (Vin − Vo)·D/(L·fs)，三角形面积给出 Io = Ipk·a/2。联立 Io = Vin·M/R 可得：

~~~text
K M² = D²(1 − M)
M = 2 D/(D + sqrt(D² + 4 K))        positive root
a = (D + sqrt(D² + 4 K))/2          0 < a < 1
δ = a − D = K/a
Ipk = 2 Io/a
~~~

程序用后一式求 δ，避免轻载时直接做 a − D 的两近数相减。R → ∞ 时公式给出 M → 1，这是理想模型的边界行为；开路、控制器停脉冲或真实轻载调节不在本模型中。

## 4. 输出电压峰峰值

电容电流近似为 iC = iL − Io。电压最低、最高点对应 iC 从负变正、从正变负的两次过零；两点间流入电容的正电荷 ΔQ 给出 ΔVC = ΔQ/C。

- **CCM**：正半部宽度是 T/2，高度 ΔIL/2。三角形面积 ΔQ = ΔIL·T/8，因此 ΔVC = ΔIL/(8·fs·C)。
- **DCM**：正半部高度 Ipk − Io；由于升、降段均为直线，其宽度为 a·T·(1 − Io/Ipk)。代入 Io/Ipk = a/2，得到 ΔVC = [Io/(fs·C)]·(1 − a/2)²。正电荷是一个三角形，零电流空档只出现在 iC 的负部分。
- **临界**：a = 1，Ipk = ΔIL = 2 Io，两式都给出 ΔVC = Io/(4·fs·C)。

输出只含该电容性分量；不加一个未经验证的 ESR 峰值，也不预测尖峰。电压纹波较大时，线性三角波和恒定 Io 近似会变差，应改用含损耗的开关时域模型或验证数据。这里没有宣称硬件精度。

进一步阅读：[Texas Instruments, *Understanding Buck Power Stages in Switchmode Power Supplies*, SLVA057](https://www.ti.com/lit/an/slva057/slva057.pdf)，特别是 §2.1 与 §2.2 的稳态导通模式讨论。上文的计算步骤可以独立复核。
