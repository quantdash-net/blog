---
title: "算全年收益，为什么要多取上一年最后一根日线？"
description: "用 2026 年的前复权日线做年报核对。比较上年末与年内首日两种分母，再用 12 个月的收益连乘复算全年结果。"
date: "2027-01-01"
category: "量化实战"
tags: ["年度复盘", "收益率", "日线", "Python SDK"]
---

年报里的全年收益和月报连乘的结果对不上，先看看一月用了哪个分母。

假设上年末收盘 100，年内第一个交易日收盘 105，年末收盘 110。从第一天收盘算起，涨幅是 4.76%。把上年末到第一个收盘之间的变化也算上，全年涨幅是 10%。两种结果都能算出来，回答的是不同的问题。

## 给年报和月报定同一个起点

这里要算的是从上年最后一个收盘到本年最后一个收盘的价格序列收益。用上年 12 月末作起点，再取本年 12 个月各自最后一个观测日，共需 13 个端点。每月收益用本月末除以上月末再减一。

把月度增长倍数连乘，中间每一个月末价格都会约掉，只剩年末价格除以上年末价格。下面用这个等式检查报表，计算过程中保留精度，只在显示时四舍五入。

~~~python
from datetime import date, datetime
from math import isclose, isfinite, prod
from zoneinfo import ZoneInfo

def annual(rows, year):
    months = [(year - 1, 12)] + [(year, m) for m in range(1, 13)]
    last, seen = {}, set()
    first = None
    for d, close in sorted(rows, key=lambda row: row[0]):
        key = (d.year, d.month)
        if key not in months:
            continue
        if d in seen or close is None or not isfinite(close) or close <= 0:
            raise ValueError("日期重复或收盘价无效")
        seen.add(d)
        last[key] = (d, close)
        if d.year == year and first is None:
            first = (d, close)
    missing = [k for k in months if k not in last]
    if missing:
        raise ValueError(f"缺少月份 {missing}")
    points = [last[k] for k in months]
    prices = [p for d, p in points]
    monthly = [b / a - 1 for a, b in zip(prices, prices[1:])]
    direct = prices[-1] / prices[0] - 1
    linked = prod(1 + r for r in monthly) - 1
    if not isclose(direct, linked, rel_tol=0, abs_tol=1e-12):
        raise ValueError("首尾计算与月度连乘不一致")
    return points, first, monthly, direct, linked
~~~

给开头的构造例子补上中间月份。特意删除上年末记录，确认程序会提示缺失，不会悄悄改用首日收盘。

~~~python
demo = [(date(2025, 12, 31), 100)]
demo += [(date(2026, m, 5), 105 if m < 12 else 110) for m in range(1, 13)]
points, first, monthly, direct, linked = annual(demo, 2026)
assert isclose(direct, 0.10) and isclose(monthly[0], 0.05)
assert round(100 * (points[-1][1] / first[1] - 1), 2) == 4.76
try:
    annual(demo[1:], 2026)
except ValueError as error:
    assert "2025, 12" in str(error)
else:
    raise AssertionError("缺基期却生成了结果")
~~~

## 复算 2026 年的 12 个月

使用 Python 3.11、QuantDash SDK 0.1.0 和沪市日线权限，按[快速开始](https://docs.quantdash.net/zh-Hans/sdk/python-quickstart)配置环境变量 `QUANTDASH_API_KEY`。三段代码在同一个 Python 环境顺序运行。

[日线请求](https://docs.quantdash.net/zh-hans/api-reference/k线数据/获取k线数据.md)从 2025 年 12 月 25 日开始，给基期留出几天。起止时间按上海时区转为毫秒，终点取 2027 年元旦零点之前一毫秒。所有价格取自同一次前复权请求。

~~~python
from quantdash import QuantDash

sh = ZoneInfo("Asia/Shanghai")
def ms(y, m, d):
    return int(datetime(y, m, d, tzinfo=sh).timestamp() * 1000)

with QuantDash() as qd:
    data = qd.klines.get("600519.SH", period="1d", adjust="forward",
                         start_time=ms(2025, 12, 25), end_time=ms(2027, 1, 1) - 1,
                         count=400)
rows = [(datetime.fromtimestamp(t / 1000, sh).date(), p)
        for t, p in zip(data["timestamp"], data["close"], strict=True)]
points, first, monthly, direct, linked = annual(rows, 2026)
base, end = points[0], points[-1]
if (base[0], first[0], end[0]) != (date(2025, 12, 31), date(2026, 1, 5),
                                   date(2026, 12, 31)):
    raise ValueError("样本端点变动，请先核对日期")
opening = first[1] / base[1] - 1
shorter = end[1] / first[1] - 1
assert isclose((1 + opening) * (1 + shorter), 1 + direct, abs_tol=1e-12)
print(len(rows), sum(d.year == 2026 for d, _ in rows), len(monthly))
print(f"首日 {opening:.4%}  首日收盘以后 {shorter:.4%}")
print(f"全年 {direct:.4%}  月度连乘 {linked:.4%}")
~~~

## 报表里差的 4.06 个百分点来自哪里

实测 `600519.SH` 返回 247 根日线，其中 2026 年有 242 根。作为分母的上年末记录是 2025 年 12 月 31 日，年内首个收盘在 1 月 5 日，末个收盘在 12 月 31 日。

| 计算区间或方法 | 结果 |
| --- | ---: |
| 上年末至年内首个收盘 | 3.5449% |
| 年内首个收盘至年末 | 14.4990% |
| 上年末至本年末 | 18.5579% |
| 12 个月增长倍数连乘后减一 | 18.5579% |

两份年报相差约 4.06 个百分点，为什么比首日的 3.5449% 还大？因为首日产生的变化也会参与后续增长。两段收益分别记为 a、b，全年是 a + b + a × b。拿全年减去 b，差额是 a × (1 + b)。上表只保留四位小数，复算请用原始精度。

用同一组端点做首尾和连乘核对，可以找出计算或舍入问题，却无法证明每个月最后一根都齐全。比如某月最后一个交易日漏了一条，两种算法仍可能一致。正式出年报前，还要把每月选中的日期与交易日历和标的实际交易情况逐一核对。

本文展示的是这次前复权收盘序列的区间变化。账户有入金、出金、交易和费用时，不能把这个结果直接填作账户收益率。关于价格口径，另见[复权参数和时间戳](/posts/kline-adjust-and-timestamps/)。
