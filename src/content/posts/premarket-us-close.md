---
title: "A 股周一盘前，应该匹配哪一天的美股收盘价？"
description: "把上海的报表截止时间与纽约的收盘数据可用时间放在同一时间轴上，逐日检查同日期拼表和简单减一天会出什么错。"
date: "2027-01-02"
category: "量化实战"
tags: ["跨市场", "回测", "时区", "Python SDK"]
---

上海时间周一早上 9 点，盘前表格需要填一列苹果公司的美股收盘价。直接按日期合并，会把纽约周一还没发生的收盘写进表格。把日期减一天又落到了周日。

可以把匹配条件写成一句话：**在报表截止时刻之前已经可用的记录里，选交易日期最近的一条。** 同时保留这条记录的来源日期，让读表的人知道它有多旧。

## 先把两只钟对准

为了把匹配逻辑和网络延迟分开测试，先设定一条回放规则：纽约时间 16:30 才允许使用该日期的收盘价。这个时刻是本文的假设，不能当成 QuantDash 的更新时间承诺。QuantDash 日线里的时间戳可用来确定市场日期，无法证明数据在历史上何时送达你的程序。

用 Python 3.11 按顺序执行三段代码。先让每个市场按自己的时区生成时间，再比较带时区的时刻。恰好在截止时刻可用的记录也可选入。

~~~python
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from math import isfinite

SH = ZoneInfo("Asia/Shanghai")
NY = ZoneInfo("America/New_York")

def ready(day):
    return datetime.combine(day, time(16, 30), tzinfo=NY)

def latest(prices, cutoff):
    if cutoff.tzinfo is None:
        raise ValueError("截止时间需要时区")
    day = max((d for d in prices if ready(d) <= cutoff), default=None)
    return None if day is None else (day, prices[day])
~~~

用构造价格测试周末、数据尚未到达和恰好到达三个边界。纽约 12 月 4 日的 16:30 对应上海 12 月 5 日的 05:30。

~~~python
fri, mon = date(2026, 12, 4), date(2026, 12, 7)
demo = {fri: 10, mon: 11}
gate = datetime(2026, 12, 5, 5, 30, tzinfo=SH)
assert latest(demo, gate - timedelta(seconds=1)) is None
assert latest(demo, gate) == (fri, 10)
assert latest(demo, datetime(2026, 12, 7, 9, tzinfo=SH)) == (fri, 10)
assert latest(demo, datetime(2026, 12, 8, 9, tzinfo=SH)) == (mon, 11)
~~~

## 对照两周的盘前报表

按 [SDK 快速开始](https://docs.quantdash.net/zh-Hans/sdk/python-quickstart) 设置环境变量 `QUANTDASH_API_KEY`。实测使用 QuantDash 0.1.0，需要沪市和美股日线权限。通过[历史 K 线接口](https://docs.quantdash.net/zh-hans/api-reference/k线数据/获取k线数据.md)取两组不复权日线，日期按各自市场时区换算。

用 `600519.SH` 已返回的日期作为这次回放的报表日期。美股多取前一个周五，以便首行也有历史候选。真实盘前任务应从预先确定的日历生成报表日期，不能指望当天的 A 股日线已经存在。

~~~python
from quantdash import QuantDash

def fetch(qd, symbol, tz, first):
    def ms(day):
        return int(datetime(2026, 12, day, tzinfo=tz).timestamp() * 1000)
    data = qd.klines.get(symbol, period="1d", count=30, adjust="none",
                         start_time=ms(first), end_time=ms(19) - 1)
    prices = {}
    for t, p in zip(data["timestamp"], data["close"], strict=True):
        day = datetime.fromtimestamp(t / 1000, tz).date()
        if not ms(first) <= t < ms(19) or day in prices:
            raise ValueError("时间越界或交易日重复")
        if p is None or not isfinite(p) or p <= 0:
            raise ValueError("收盘价不可用")
        prices[day] = p
    if not prices:
        raise ValueError("未取到日线")
    return prices

with QuantDash() as qd:
    cn = fetch(qd, "600519.SH", SH, 7)
    us = fetch(qd, "AAPL.US", NY, 4)

matched = {}
future = missing = 0
for day in sorted(cn):
    cutoff = datetime.combine(day, time(9), tzinfo=SH)
    future += day in us and ready(day) > cutoff
    missing += (day - timedelta(days=1)) not in us
    item = latest(us, cutoff)
    if item is not None:
        assert ready(item[0]) <= cutoff
        matched[day] = item
    print(day, item[0] if item else "无候选")
print(len(cn), len(us), future, missing, len(matched))
~~~

## 10 个早晨，三种结果

2026 年 12 月 7 日至 18 日，沪市样本返回 10 个日期。美股从 12 月 4 日开始，共返回 11 个日期。按上述假设复算得到：

| 匹配方法 | 结果 |
| --- | --- |
| 上海和纽约的日期相等 | 10 行都有数，但全部晚于报表截止时刻才允许使用 |
| 上海日期减一个自然日 | 8 行有数，两个周一都找不到对应的周日记录 |
| 按可用时刻选最近一条 | 10 行都有候选，且没有一条越过截止时刻 |

12 月 7 日和 14 日两个周一分别匹配到 4 日和 11 日的美股收盘。12 月 8 日周二匹配到 7 日。这个例子里，检查“合并后有没有空值”反而会放过第一种错误。

## 有可用候选，还要查它够不够新

如果周五那根日线在采集时漏掉了，程序仍可能选到周四。实际报表应对照预期交易日历，记录来源日和接收时间，过旧时给出提示。实盘回放若保存了每条记录首次可读的时间，应直接用它代替假设的 16:30。没有接收日志时，这个实验只能检验时间匹配规则，无法还原历史延迟和事后修订。

只想把时间戳显示为当地时间，可以先看[各市场的时区换算](/posts/quote-timestamp-market-time/)。做跨市场回测还要保留报表的截止时刻，才能检查每一行当时是否可用。
