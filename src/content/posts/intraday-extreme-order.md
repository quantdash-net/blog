---
title: "日线看不出先高后低，怎样用分钟线还原盘中顺序？"
description: "对照同一交易日的日线和 1 分钟线，定位最高价与最低价首次出现的分钟。处理重复触价、午休、缺分钟和同一分钟触及两端的情况。"
date: "2026-12-30"
category: "接口教程"
tags: ["分钟K线", "回测", "数据质量", "Python SDK"]
---

假设一只股票开盘 10 元，最高 12 元，最低 9 元，收盘 11 元。这两条盘中路径都能画出同一根日 K。

| 构造路径 | 开盘 | 第一次转折 | 第二次转折 | 收盘 |
| --- | ---: | ---: | ---: | ---: |
| A | 10 | 12 | 9 | 11 |
| B | 10 | 9 | 12 | 11 |

如果只保存了日线，就无法区分这两条路径。要核对当天先见高点还是先见低点，可以把问题缩小到**日最高价和日最低价各自第一次出现在哪一分钟**。

## 同一个价位出现多次，取哪一次

在分钟线里寻找 `high` 等于日最高价的记录，从中取最早时间戳。最低价同理。两个时间戳相等时，分钟粒度不足以判断先后，保留“无法判断”这个结果。

使用 Python 3.11，按顺序执行以下三段代码。前两段不用 Key。

~~~python
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from math import isfinite

SH = ZoneInfo("Asia/Shanghai")


def first_extremes(bars, high, low):
    if not bars or not (isfinite(high) and isfinite(low) and high >= low > 0):
        raise ValueError("缺少分钟线或日线价格异常")
    if any(not (isfinite(h) and isfinite(l) and h >= l > 0) for _, h, l in bars):
        raise ValueError("分钟价格异常")
    if max(h for _, h, _ in bars) != high or min(l for _, _, l in bars) != low:
        raise ValueError("两种周期的高低点不一致")
    first_high = min(t for t, h, _ in bars if h == high)
    first_low = min(t for t, _, l in bars if l == low)
    if first_high == first_low:
        return "同一分钟，无法判断", first_high, first_low
    order = "先高后低" if first_high < first_low else "先低后高"
    return order, first_high, first_low
~~~

先用三组构造数据核对。每个元组依次是分钟序号、最高价和最低价。第一组故意打乱顺序，最高价在第 1 和第 3 分钟都出现过。

~~~python
repeated = [(3, 12, 10), (2, 11, 9), (1, 12, 10)]
assert first_extremes(repeated, 12, 9) == ("先高后低", 1, 2)
assert first_extremes([(1, 10, 9), (2, 12, 10)], 12, 9) == ("先低后高", 2, 1)
assert first_extremes([(1, 12, 9)], 12, 9)[0] == "同一分钟，无法判断"
~~~

如果第一组只保留最后一次触及最高价的记录，结论就会反过来。数据是否已经按时间排序，也不该影响答案。

## 实测一个已经结束的交易日

取 `600519.SH` 在 2026 年 12 月 15 日的日线和历史 1 分钟线。两次都指定 `adjust="none"`，用上海时间构造同一自然日的毫秒闭区间。历史日期使用 [klines.get](https://docs.quantdash.net/zh-hans/api-reference/k线数据/获取k线数据.md)，需要同时具备该日期的日线和历史分钟线权限。

实测使用 QuantDash SDK 0.1.0，安装和环境变量 `QUANTDASH_API_KEY` 的设置见[快速开始](https://docs.quantdash.net/zh-Hans/sdk/python-quickstart)。本例按这一天实际看到的标签验证覆盖范围。

- 上午从 09:30 到 11:30，含两端，共 121 个标签。
- 下午从 13:01 到 15:00，含两端，共 120 个标签。

这组标签只用于核对下面的固定样本。切换标的、交易日或数据源时，需要重新确认交易时段和时间标记规则。

~~~python
from quantdash import QuantDash

start = datetime(2026, 12, 15, tzinfo=SH)

def ms(t):
    return int(t.timestamp() * 1000)

opts = dict(adjust="none", count=500, start_time=ms(start),
            end_time=ms(start + timedelta(days=1)) - 1)
with QuantDash() as qd:
    daily = qd.klines.get("600519.SH", period="1d", **opts)
    minute = qd.klines.get("600519.SH", period="1m", **opts)

def unpack(data):
    return list(zip(data["timestamp"], data["high"], data["low"], strict=True))

day_bars = unpack(daily)
if len(day_bars) != 1 or not opts["start_time"] <= day_bars[0][0] <= opts["end_time"]:
    raise ValueError("需要指定日期的一根日线")
_, high, low = day_bars[0]
bars = unpack(minute)
# 本例检验的是这一天、这一数据源的分钟标签。
labels = [*range(9 * 60 + 30, 11 * 60 + 31), *range(13 * 60 + 1, 15 * 60 + 1)]
expected = [ms(start + timedelta(minutes=i)) for i in labels]
if sorted(t for t, _, _ in bars) != expected:
    raise ValueError("分钟标签缺失、重复或与样本口径不同")

order, h, l = first_extremes(bars, high, low)

def clock(t):
    return datetime.fromtimestamp(t / 1000, SH).strftime("%H:%M")

print(len(bars), order, "首次最高", clock(h), "首次最低", clock(l))
~~~

核验结果如下，时间均为上海时间的分钟标签。

| 检查项 | 结果 |
| --- | --- |
| 日线与分钟线 | 1 根日线，241 根分钟线 |
| 当日最高价 | 分钟最高价的最大值与日线一致，首次出现于 10:04 |
| 当日最低价 | 分钟最低价的最小值与日线一致，首次出现于 14:07 |
| 先后关系 | 先高后低 |

这一天两个极值各只出现了一次。把分钟线按时间升序排列，分别找出最高价最大和最低价最小的第一条记录，也得到 10:04 和 14:07。

## 只核对价格，为什么仍可能判错

回到第一组构造数据。如果漏掉第 1 分钟，剩下的记录依旧能拼出最高价 12 和最低价 9，但程序会把第 3 分钟当成首次见高。**即使日线与分钟线的极值完全相同，缺失的分钟也可能改变顺序。** 这就是取数代码先核对整组时间标签的原因。

还有两个边界。午休之间没有连续的分钟标签，无需补价格。盘中尚未结束时，当天的极值可能继续变化，应等完整交易日结束后再做这项核对。分钟标签也无法精确到成交秒数，更不能用于推断同一分钟内两笔成交的先后。
