---
title: "241 根一分钟线怎么合成 8 根半小时线？"
description: "用原生 30 分钟 K 线核对本地重采样，定位第一根开盘价的偏差。按上海时间分上午和下午，检查 09:30 标签、午休与缺失分钟。"
date: "2027-01-01"
category: "接口教程"
tags: ["分钟K线", "重采样", "数据质量", "Python SDK"]
---

自己合成的半小时 K 线，第一根开盘价和接口对不上，后面七根却完全一致。排查这个问题，可以先把第一组的时间标签写出来。

在这次深圳市场样本中，第一根半小时线标为 10:00。从 10:00 往前数 30 条，最早一条是 09:31，前面还剩一个 09:30。该把它丢掉，还是放进第一组？我们拿同一标的、同一天、同一复权口径的两个周期做对照。

## 按时间划组，先检查标签

以下时间都按上海时区表示。为方便计算，把时刻换成从零点起的分钟数，例如 09:30 是 570。这里采用一套待验证的分组方案。

| 结束标签 | 纳入的一分钟标签 | 条数 |
| --- | --- | ---: |
| 10:00 | 09:30 至 10:00，含两端 | 31 |
| 10:30、11:00、11:30 | 从上一组结束后的下一分钟开始 | 每组 30 |
| 13:30 | 13:01 至 13:30 | 30 |
| 14:00、14:30、15:00 | 从上一组结束后的下一分钟开始 | 每组 30 |

开盘取第一条，收盘取最后一条，最高和最低遍历整组。先检验标签再取值，避免丢掉一条后把后面的数据向前挪。只比较四个价格，不对量额作加总假设。

~~~python
from datetime import datetime, timedelta
from math import isfinite
from zoneinfo import ZoneInfo

ends = [600, 630, 660, 690, 810, 840, 870, 900]

def labels(end, include_open):
    start = 570 if end == 600 and include_open else end - 29
    return range(start, end + 1)

def combine(bars, include_open=True):
    expected = {t for end in ends for t in labels(end, True)}
    if set(bars) != expected:
        raise ValueError("分钟标签与样本不符")
    result = {}
    for end in ends:
        group = [bars[t] for t in labels(end, include_open)]
        result[end] = (group[0][0], max(r[1] for r in group),
                       min(r[2] for r in group), group[-1][3])
    return result
~~~

构造一个只有 09:30 与其余分钟不同的例子。再拿掉一条下午记录，确保缺口会让程序停下来。

~~~python
demo = {t: (10, 11, 9, 10) for t in [*range(570, 691), *range(781, 901)]}
demo[570] = (12, 12, 10, 10)
assert combine(demo)[600] == (12, 12, 9, 10)
assert combine(demo, False)[600] == (10, 11, 9, 10)
assert len(combine(demo)) == 8
del demo[781]
try:
    combine(demo)
except ValueError as error:
    assert "标签" in str(error)
else:
    raise AssertionError("未识别 13:01 缺失")
~~~

## 用接口直接返回的半小时线验算

使用 Python 3.11 和 QuantDash SDK 0.1.0，按[快速开始](https://docs.quantdash.net/zh-Hans/sdk/python-quickstart)设置 `QUANTDASH_API_KEY`，顺序运行本文三段代码。需要该标的历史分钟线权限。两个周期都用[历史 K 线接口](https://docs.quantdash.net/zh-hans/api-reference/k线数据/获取k线数据.md)，不复权。

~~~python
from quantdash import QuantDash

sh = ZoneInfo("Asia/Shanghai")
day = datetime(2026, 12, 22, tzinfo=sh)
start = int(day.timestamp() * 1000)
stop = int((day + timedelta(days=1)).timestamp() * 1000) - 1

def read(qd, period):
    data = qd.klines.get("000001.SZ", period=period, adjust="none",
                         start_time=start, end_time=stop, count=400)
    columns = ("timestamp", "open", "high", "low", "close")
    bars = {}
    for t, o, h, l, c in zip(*(data[k] for k in columns), strict=True):
        minute, remainder = divmod(t - start, 60000)
        if not start <= t <= stop or remainder or minute in bars:
            raise ValueError("时间戳越界、未对齐整分钟或重复")
        if not all(isfinite(p) and p > 0 for p in (o, h, l, c)):
            raise ValueError("价格无效")
        if not (l <= min(o, c) <= max(o, c) <= h):
            raise ValueError("高低价未覆盖开收盘")
        bars[minute] = (o, h, l, c)
    return bars

with QuantDash() as qd:
    minute = read(qd, "1m")
    native = read(qd, "30m")
if sorted(native) != ends:
    raise ValueError("半小时标签与预期不符")
print(len(minute), len(native))
for keep in (False, True):
    local = combine(minute, keep)
    differences = [(f"{t//60:02d}:{t%60:02d}", name)
                   for t in ends for i, name in enumerate(("开", "高", "低", "收"))
                   if local[t][i] != native[t][i]]
    print(keep, 32 - len(differences), differences)
~~~

## 只差一个开盘价

2026 年 12 月 22 日的 `000001.SZ` 返回 241 条一分钟记录和 8 条半小时记录。按结束时间逐根比较，8 组各有 4 个价格字段，共 32 项。

| 本地处理方案 | 相同字段 | 不同字段 |
| --- | ---: | --- |
| 首组从 09:31 开始 | 31 / 32 | 10:00 这根线的开盘价 |
| 首组从 09:30 开始 | 32 / 32 | 无 |

第一种方案如果只核对收盘价，8 根都会通过。对照开盘价才会发现，本地用的是 09:31 的开盘，接口返回值却与 09:30 的开盘一致。当天 09:30 没有改变这一组的高低价，但前面的构造例子说明，换一组价格就可能连最高价也一起改变。

这里只验证了一个完整交易日的价格字段，不能据此认定所有市场、所有日期都要把第一组设成 31 条。迁移到其他来源时，先检查标签代表区间的哪一端，开场是否单列，午休后第一条标在几点。若仍在盘中，未结束的半小时也要单独处理。只需要现成半小时线时，可以直接[请求历史分钟线](/posts/historical-minute-klines/)。
