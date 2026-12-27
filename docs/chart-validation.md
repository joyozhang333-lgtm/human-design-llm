# 排盘计算对照与已知差异

这次用 256 个按固定间隔生成的时刻，分别在本地运行三套排盘程序。对照能发现计算规则和时区处理上的偏差，不能证明人类图可以预测性格、职业表现或人生事件。所有输入均为合成数据，未向外部服务提交个人出生资料。

## 比较方法

以 1950 年 1 月 1 日零时 UTC 为第 0 项，每次增加 103 天 137 分钟，最后一项是 2021 年 12 月 23 日 06:15 UTC。每张图分别核对人格和设计各 13 个激活位置，共 6,656 项。三套程序均采用热带黄道、真交点，设计时间按太阳回退 88° 计算。

- 本产品使用 [PyHD 的星历与通道数据](https://github.com/ppo/pyhd/tree/d80aef667e561fb588dd883f8ce39ceea9593a12)，本次环境为 Swiss Ephemeris 2.10.03 内置 Moshier 星历。
- [Open HD](https://github.com/Unforced-Dev/open-human-design) 使用 [NatalEngine](https://github.com/Unforced-Dev/natalengine)。本次直接运行 natalengine 1.8.3，使用另一套星历 astronomy-engine 2.1.19。
- [human-design-py 的固定版本](https://github.com/geodetheseeker/human-design-py/blob/7cf0a0f5f066c99fa6b7b71a5f3d82dc09a5ef9f/chart.py) 独立计算闸门和通道，同样依赖 Swiss Ephemeris。仅执行离线计算模块，跳过地址查询和网络服务。

## 结果

表内为与本产品相同的项数。纯生产者与显示生产者分开比较，三种投射者合并比较。意志力权威的两种子类归到一类，简单二分和宽二分也合并。中心和通道按整张图的集合比较，不计显示顺序。

| 核对项 | NatalEngine | human-design-py |
| --- | ---: | ---: |
| 类型 | 256 / 256 | 252 / 256 |
| 权威 | 256 / 256 | 249 / 256 |
| 人生角色 | 255 / 256 | 256 / 256 |
| 定义分组数 | 256 / 256 | 未提供 |
| 已定义中心 | 256 / 256 | 232 / 256 |
| 完整通道集合 | 256 / 256 | 211 / 256 |
| 闸门 | 6,656 / 6,656 | 6,656 / 6,656 |
| 闸门与爻线同时相同 | 6,644 / 6,656 | 6,656 / 6,656 |

### 这次改了什么

- 旧版和 NatalEngine 比较时有 29 张显示生产者被标为纯生产者。旧规则漏掉了荐骨本身也是动力中心。现在按完整通道形成的连通分组判断，既覆盖 20–34 直接连喉，也包含经 G 中心等间接相连的情形。分属两组时，不算相连。[类型规则](https://jovianarchive.com/pages/generator-human-design)
- 旧版总把投射者归为能量型。按实际定义中心区分后，13 张归为经典型，8 张归为精神型。另有两张意志力中心通过 25–51 和 G 中心接通喉咙，改为显示型意志力权威。脾权威统一用 `splenic`，脾中心仍为 `spleen`，解读可以匹配对应内容。[投射者分型依据](https://jovianarchive.com/blogs/chart-interpretations-components/the-three-kinds-of-projectors) · [意志力权威依据](https://jovianarchive.com/pages/ego-manifested-authority-in-human-design-the-will-that-speaks)
- 单独校验了上海历史夏令时、纽约时钟前拨和回拨、澳大利亚豪勋爵岛半小时回拨。无效时刻和同一钟面时间对应两个时刻的输入会给出提示。区间按 UTC 的实际经过时间采样，回拨时分别保留两次时刻与偏移，前拨时跳过不存在的时刻。区间检查只代表所采样的时刻，采样间隔内仍可能有短暂变化。

### 如何理解余下的差异

NatalEngine 与本产品的 12 项爻线差异均落在分界附近，涉及 8 张图。第 177 项为 1999 年 12 月 17 日 20:09 UTC，太阳黄经分别约为 265.437452° 和 265.437730°，分界在 265.437500°。前者给出 3/6，后者给出 4/6。同一时刻在 human-design-py 也得到 4/6。本产品将出生时间调早一分钟即得到 3/6。人格或设计太阳距离爻线边界不足 0.001° 时，产品会给出核对时间的提示。该阈值用于提醒，不能视作星历误差上限。

human-design-py 本次版本的通道表有 34 项，缺少 10–34 和 10–57。在 45 张通道集合不同的图中，差异全部来自这两条通道。该实现还将无定义中心的反映者归为环境权威，本产品保留月亮权威。这些差异记录在表中，不按多数票修改结果。

## 复现

日常回归只需已安装本项目依赖的 Python 环境。

```sh
python -m pytest -q tests/test_chart_crosscheck.py tests/test_engine.py tests/test_input.py tests/test_uncertainty.py
```

完整对照另需 Node.js 20 或更高版本。在仓库根目录执行以下命令。下载依赖后可断网运行。第三方源码只保存在临时目录，核对固定版本和文件标识后才取其中的离线计算函数。

```sh
(
  set -eu
  repo="$PWD"
  refs="$(mktemp -d)"
  cd "$refs"
  npm install --ignore-scripts --no-audit --no-fund --no-save natalengine@1.8.3 astronomy-engine@2.1.19
  curl -fsSL https://raw.githubusercontent.com/geodetheseeker/human-design-py/7cf0a0f5f066c99fa6b7b71a5f3d82dc09a5ef9f/chart.py -o chart.py
  test "$(git hash-object chart.py)" = f6166ec1a1e57d6cb9f1909096dffaedd2a93532
  {
    echo 'import swisseph as swe'
    sed -n '/^swe.set_ephe_path/,/^if __name__ ==/p' chart.py | sed '$d'
  } > hd_reference.py
  PYTHONPATH="$repo:$refs" python "$repo/tests/compare_chart_engines.py"
)
```
