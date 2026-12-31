---
title: "两只 ETF 算相关系数，缺一天收盘价会影响几对收益？"
description: "用两只沪市 ETF 做一次可重复的删行实验。对照只匹配结束日期和同时匹配起止日期的结果，检查皮尔逊相关系数实际用了哪些区间。"
date: "2026-12-31"
category: "量化实战"
tags: ["ETF", "相关系数", "回测", "Python SDK"]
---

周二 B 缺了一条收盘价。周三算收益时，A 用周二收盘作分母，B 往前找到周一。两列收益都标着周三，实际覆盖的时间却不同。

[按交易日整理收益率](/posts/two-symbol-aligned-returns/)时，每只标的可以各自回看上一根有效收盘。要研究两只 ETF 在相同时间段内的联动，还得核对每一对收益的起点。

| 构造区间 | A | B | 能否配对 |
| --- | --- | --- | --- |
| 周一到周二 | 有 | 缺终点 | 否 |
| 周二到周三 | 有 | 缺起点 | 否 |
| 周三到周四 | 有 | 有 | 是 |

如果先把周二整行删掉，再算收益，两边都会得到周一到周三的收益。这样可以研究共同观测点之间的变化，却混入了一个跨度更长的区间。这里选择固定原来的日期序列，只统计相邻两端都有价格的区间。

## 用两个日期做配对键

三段代码按顺序执行，前两段只需要 Python 3.11。输入为日期到收盘价的字典。先求各自的简单收益，再分别用结束日期和完整区间配对。皮尔逊相关系数用未四舍五入的收益计算，任一列没有波动或不足两对时留空。

~~~python
from math import isfinite
from statistics import correlation
from datetime import datetime
from zoneinfo import ZoneInfo

def paired(a, b, *, end_only=False):
    def returns(prices):
        dates = sorted(prices)
        if not all(isfinite(p) and p > 0 for p in prices.values()):
            raise ValueError("收盘价无效")
        return {(j if end_only else (i, j)): prices[j] / prices[i] - 1
                for i, j in zip(dates, dates[1:])}

    x, y = returns(a), returns(b)
    keys = sorted(x.keys() & y.keys())
    xs, ys = [x[k] for k in keys], [y[k] for k in keys]
    r = correlation(xs, ys) if len(set(xs)) > 1 and len(set(ys)) > 1 else None
    return keys, r
~~~

下面用 1 到 4 表示四个连续观察日。B 在第 2 天缺价。只看结束日会保留第 3 天，核对起点后只剩最后一对。

~~~python
a = {1: 10, 2: 12, 3: 11, 4: 12}
b = {1: 20, 3: 21, 4: 19}
assert paired(a, b, end_only=True)[0] == [3, 4]
assert paired(a, b) == ([(3, 4)], None)
assert paired(a, dict.fromkeys(a, 10))[1] is None
~~~

## 用完整样本做一次删行实验

按 [Python SDK 快速开始](https://docs.quantdash.net/zh-Hans/sdk/python-quickstart) 配置 `QUANTDASH_API_KEY`，需要标的元数据与这两只 ETF 的日线权限。实测用 QuantDash 0.1.0，通过[批量 K 线接口](https://docs.quantdash.net/zh-hans/api-reference/k线数据/批量获取k线数据.md)读取前复权收盘价。这里研究交易所价格的变化，不涉及基金净值。

~~~python
from quantdash import QuantDash

sh = ZoneInfo("Asia/Shanghai")
def ms(month, day):
    return int(datetime(2026, month, day, tzinfo=sh).timestamp() * 1000)

symbols = ["510300.SH", "510500.SH"]
with QuantDash() as qd:
    meta = qd.instruments.get(symbols)
    if {(m["symbol"], m["type"], m["exchange"]) for m in meta} != {
            (s, "etf", "SH") for s in symbols}:
        raise ValueError("标的身份与预期不符")
    data = qd.klines.batch(symbols, period="1d", count=60, adjust="forward",
                           start_time=ms(11, 2), end_time=ms(12, 19) - 1)

def closes(series):
    result = {}
    for t, price in zip(series["timestamp"], series["close"], strict=True):
        day = datetime.fromtimestamp(t / 1000, sh).date().isoformat()
        if day in result or not "2026-11-02" <= day <= "2026-12-18":
            raise ValueError("日期重复或越界")
        result[day] = price
    return result

x, y = (closes(data[s]) for s in symbols)
if x.keys() != y.keys() or len(x) != 35:
    raise ValueError("样本已变，请先复核覆盖范围")
damaged = y.copy()
del damaged["2026-12-08"]
full, r0 = paired(x, y)
ends, r1 = paired(x, damaged, end_only=True)
strict, r2 = paired(x, damaged)
print(len(full), r0, len(ends), r1, len(strict), r2)
print(sorted(set(full) - set(strict)))
~~~

## 看看少掉的是哪两对

2026 年 11 月 2 日至 12 月 18 日，两个代码各返回 35 根日线，日期集合相同。12 月 8 日的数据在原始响应里存在，缺口由上面的代码在 B 的副本里人为制造。

| 数据和配对方法 | 收益对数 | 皮尔逊相关系数 |
| --- | ---: | ---: |
| 原始样本，起止日均匹配 | 34 | 0.914366 |
| 删行后，只匹配结束日 | 33 | 0.891001 |
| 删行后，起止日均匹配 | 32 | 0.918880 |

第一对是 **12 月 7 日到 8 日**，B 缺了终点。第二对是 **12 月 8 日到 9 日**，B 缺了起点。只按结束日配对时，12 月 9 日这一行仍参与计算，A 从 8 日算起，B 却从 7 日算起。这就是 33 和 32 相差的那一对。

严格配对后的相关系数比原始值略高，因为参与计算的样本变了。没法从这次实验推断删行总会提高或降低相关系数。复核研究结果时，最好把配对区间和有效对数一起保存。

还有一种缺口两列都看不出来。如果两边同时漏掉 8 日，7 日到 9 日的起止键仍会一致。需要严格的单交易日收益时，应先用独立交易日历列出预期相邻区间，逐一核对。本文只验证两个序列的区间能否对应。
