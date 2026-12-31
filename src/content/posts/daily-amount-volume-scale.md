---
title: "成交额除以成交量，为什么算出的均价跑到了最高价之外？"
description: "用沪港两组不复权日线，逐日推导成交额与成交量的可行换算范围。识别跨市场误用倍率的情况，并给无法判断的记录留出位置。"
date: "2026-12-31"
category: "接口教程"
tags: ["成交量", "数据质量", "港股", "Python SDK"]
---

假设一根日线最低 9 元、最高 11 元，成交额 20,000，成交量 20。直接相除得到 1,000，显然和当天的价格范围对不上。把分母乘 100 就得到 10。换一只标的，还能继续乘 100 吗？

[日内累计 VWAP 示例](/posts/intraday-vwap/)使用了一个给定的单位假设。这里反过来，从每根日线允许的价格范围出发，检验一个换算倍数能否解释**整段样本**。

## 把每一天变成一个约束

设成交额为 A，成交量为 V，候选倍数为 k。假设成交额和成交量统计的是同一批交易，且这些成交都落在不复权最低价 L 与最高价 H 之间，那么成交均价 A / (V × k) 也要落在其中。各项为正时，移项得到：

**A / (V × H) ≤ k ≤ A / (V × L)**

把所有日期的下界取最大值、上界取最小值，就得到整段样本可接受的范围。若下界大于上界，没有一个固定倍数能解释所有有效日。这里的 k 是两个字段相对价格的综合换算倍数，单靠它无法分别确定成交额和成交量的单位。

下面三段代码按顺序运行。前两段用 Python 3.11 标准库。为避免除法把恰好触及边界的样本误判为越界，逐日计数用十进制乘法比较。

~~~python
from decimal import Decimal
from datetime import datetime
from zoneinfo import ZoneInfo

def audit(rows):
    factors = [Decimal(10) ** i for i in range(-3, 4)]
    hits = dict.fromkeys(factors, 0)
    valid = skipped = 0
    left, right = Decimal(0), Decimal("Infinity")
    for row in rows:
        if any(x is None for x in row):
            skipped += 1
            continue
        a, v, low, high = (Decimal(str(x)) for x in row)
        if (not all(x.is_finite() and x > 0 for x in (a, v, low, high))
                or low > high):
            skipped += 1
            continue
        valid += 1
        left = max(left, a / (v * high))
        right = min(right, a / (v * low))
        for k in factors:
            hits[k] += low * v * k <= a <= high * v * k
    return valid, skipped, hits, (left, right) if valid else None
~~~

用开头的构造数据，加上一条零成交记录。再放入另一个无法共用同一倍率的交易日，检查程序能否识别交集为空。

~~~python
example = (20000, 20, 9, 11)
n, skip, hits, bounds = audit([example, (0, 0, 9, 11)])
assert (n, skip, hits[100], hits[1]) == (1, 1, 1, 0)
assert bounds[0] <= 100 <= bounds[1]
lo, hi = audit([example, (200, 20, 9, 11)])[3]
assert lo > hi
assert audit([(None, 20, 9, 11)])[3] is None
~~~

## 在两只股票上做同一项检查

按 [SDK 快速开始](https://docs.quantdash.net/zh-Hans/sdk/python-quickstart) 设置环境变量 `QUANTDASH_API_KEY`。实测使用 QuantDash 0.1.0，需要沪市和港股日线权限。[日线接口](https://docs.quantdash.net/zh-hans/api-reference/k线数据/获取k线数据.md)列出了成交额和成交量字段。这里显式取不复权价格，避免把变换后的价格和原始成交统计混在一起。

~~~python
from quantdash import QuantDash

def sample(qd, symbol, zone):
    tz = ZoneInfo(zone)
    def ms(day):
        return int(datetime(2026, 12, day, tzinfo=tz).timestamp() * 1000)

    data = qd.klines.get(symbol, period="1d", adjust="none", count=30,
                         start_time=ms(1), end_time=ms(19) - 1)
    days = [datetime.fromtimestamp(t / 1000, tz).date() for t in data["timestamp"]]
    if (not days or len(set(days)) != len(days)
            or not all("2026-12-01" <= str(d) <= "2026-12-18" for d in days)):
        raise ValueError("请检查日线日期")
    rows = list(zip(data["amount"], data["volume"], data["low"],
                    data["high"], strict=True))
    if len(rows) != len(days):
        raise ValueError("日期与数值列长度不一致")
    return rows

with QuantDash() as qd:
    samples = {s: sample(qd, s, zone) for s, zone in
               [("600519.SH", "Asia/Shanghai"), ("00700.HK", "Asia/Hong_Kong")]}
for symbol, rows in samples.items():
    n, skip, hits, bounds = audit(rows)
    zero_amount = sum(a == 0 and v is not None and v > 0 for a, v, _, _ in rows)
    print(symbol, n, skip, zero_amount, {str(k): v for k, v in hits.items() if v})
    print("无有效样本" if bounds is None else
          "没有共同倍数" if bounds[0] > bounds[1] else bounds)
~~~

## 先看有效天数，再看倍率

2026 年 12 月 1 日至 18 日，两次请求各返回 14 根日线。下表的范围取四位小数，程序判定时使用未展示舍入的数值。

| 标的 | 有效日 / 返回日 | 成交额为零且成交量为正 | 可行范围 |
| --- | ---: | ---: | --- |
| 600519.SH | 14 / 14 | 0 | 99.6161 至 100.4334 |
| 00700.HK | 0 / 14 | 14 | 无法计算 |

对第一只股票，七个候选倍数中仅 100 通过了全部 14 天的检查。用 1 时没有一天通过。这个结论只针对表中的样本与候选集合，区间里还存在其他可行数值。

第二只股票更容易误读。如果直接拿零成交额去除以正的成交量，均价会落在最低价之下，无论乘多少倍都一样。这里可以确认的是**这次返回的成交额字段为零**。无法据此推断当天没有成交，也不能推断所有港股的字段表现或零值的成因。

做报表时，把“无有效样本”和“有效样本之间互相矛盾”分开处理。前者先核查字段可用性，均价留空。后者再逐日检查高低价、量额的统计范围、取整及复权设置。不要为了消除越界而给每一天另选一个倍数。
