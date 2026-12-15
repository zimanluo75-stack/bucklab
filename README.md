# BuckLab

可复现的降压型 DC–DC 变换器教学算例。输入直流母线、占空比、L、C、开关频率和负载电阻，输出工作模式、临界负载、电感电流与电容性电压纹波。支持一次扫多个负载和文本、JSON、CSV 三种输出，不依赖第三方库。

## 快速运行 / Quick start

要求 Python 3.10 或更高版本。在含本文件的项目根目录运行；Windows 可将 `python` 替换为 `py -3`。

~~~sh
python -m bucklab --vin-v 24 --duty 0.5 --l-h 50e-6 --c-f 100e-6 --fs-hz 100000 --r-ohm 10 20 40
python -m bucklab --vin-v 24 --duty 0.5 --l-h 50e-6 --c-f 100e-6 --fs-hz 100000 --r-ohm 10 20 40 --format csv
python -m bucklab --vin-v 24 --duty 0.5 --l-h 50e-6 --c-f 100e-6 --fs-hz 100000 --r-ohm 40 --format json
python -m unittest discover -s tests -v
~~~

所有输入使用 SI 单位：`--vin-v` 是伏特；`--duty` 为 0 到 1 之间的比值；`--l-h` 是亨利；`--c-f` 是法拉；`--fs-hz` 是赫兹；`--r-ohm` 是欧姆。`50e-6 H` 表示 `50 µH`，不接受带单位后缀的输入。JSON 的 `cases` 总是数组，每项是一个平面记录；CSV 使用同一组列。参数不合法时返回错误，不输出部分报告。

本例的临界负载是 **20 Ω**，可以只改变负载，看电流谷值何时首次降到零：

| R / Ω | 模式 | Vout / V | 电感电流谷值 / A | 电感电流峰峰值 / A | 电容电压峰峰值 / mV |
| ---: | --- | ---: | ---: | ---: | ---: |
| 10 | CCM，连续导通 | 12 | 0.6 | 1.2 | 15.00 |
| 20 | BOUNDARY，临界导通 | 12 | 0 | 1.2 | 15.00 |
| 40 | DCM，断续导通 | 14.8328 | 0 | 0.9167 | 13.15 |

固定占空比时，轻载进入 DCM 后，输出均值不再等于输入乘占空比；这里没有闭环稳压。完整机器可读结果见 [边界扫参 CSV](examples/boundary-cases.csv)。

作为模块使用：

~~~python
from bucklab import BuckInputs, analyze

r = analyze(BuckInputs(vin_v=24, duty=0.5, l_h=50e-6, c_f=100e-6, fs_hz=100e3, r_ohm=40))
print(r.mode, r.output_voltage_v, r.inductor_current_at(0.5))
~~~

## 适用范围

分析理想电压源、开关、二极管、L 和 C，假设固定占空比、恒频、纯阻性负载、周期稳态和小输出纹波。`capacitor_ripple_pp_v` 是由电容充放电预测的峰峰值，不是硬件实测纹波；未计 ESR、ESL、开关尖峰、二极管压降、损耗、磁饱和、闭环动态或同步整流负电流。电压纹波达到估计均值的 5% 时给出提示，这只是教学检查线，不是精度保证。不要把这个模型用作器件安全裕量或硬件设计的唯一依据。

[公式与推导](docs/model.md) · [维护与发布前检查](MAINTAINING.md)

当前为首个评审版本，尚未指定发行许可证。
