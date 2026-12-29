---
title: "把快照的毫秒时间戳换算成各市场的本地时间"
description: "按标的代码后缀选择时区，把 quotes 快照的毫秒 timestamp 换算成上海、香港或纽约的本地时间，便于对照行情发生的时刻。"
date: "2026-12-15"
category: "接口教程"
tags: ["实时行情", "时间戳", "多市场", "Python SDK"]
---

同一份自选里如果同时有 A 股、港股和美股，快照里的 `timestamp` 都是毫秒整数，直接看数字很难知道它对应哪个市场的几点。下面按代码后缀选择时区，把快照时间换算成该市场的本地时间。K 线区间端点的时区写法见 [K 线的复权参数和毫秒时间戳](/posts/kline-adjust-and-timestamps/)。

## 后缀对应的时区

和 SDK 0.1.0 显示 K 线 `trade_date` 的方式一致，按后缀选时区：

| 后缀 | 时区 |
| --- | --- |
| `.SH`、`.SZ`、`.BJ` | `Asia/Shanghai` |
| `.HK` | `Asia/Hong_Kong` |
| `.US` | `America/New_York` |

美东有夏令时，用 `America/New_York` 会自动处理，不要写死成固定的小时差。认不出后缀时，这一行的市场时间留空，不猜时区。

## 取快照并换算

~~~python
from datetime import datetime
from zoneinfo import ZoneInfo

SUFFIX_TZ = {
    "SH": "Asia/Shanghai",
    "SZ": "Asia/Shanghai",
    "BJ": "Asia/Shanghai",
    "HK": "Asia/Hong_Kong",
    "US": "America/New_York",
}


def market_time(symbol: str, timestamp_ms: int | None) -> str | None:
    """把毫秒时间戳换算成代码后缀对应市场的本地时间。后缀未知或时间缺失时返回 None。"""
    if timestamp_ms is None or "." not in symbol:
        return None
    tz = SUFFIX_TZ.get(symbol.rsplit(".", 1)[1].upper())
    if tz is None:
        return None
    return datetime.fromtimestamp(timestamp_ms / 1000, ZoneInfo(tz)).strftime("%Y-%m-%d %H:%M:%S %Z")
~~~

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
quotes = qd.quotes.get(symbols=["600519.SH", "00700.HK", "AAPL.US"])
for q in quotes:
    print(q["symbol"], q.get("timestamp"), market_time(q["symbol"], q.get("timestamp")))
~~~

## 同一个毫秒，不同市场的本地时间

下面的毫秒是构造的，用来看时区换算，不是某次快照。

~~~python
stamp = 1781766000000  # 构造的毫秒
assert market_time("600519.SH", stamp).startswith("2026-06-18 15:00:00")
assert market_time("AAPL.US", stamp).startswith("2026-06-18 03:00:00")
assert market_time("600519.SH", 1781812800000).startswith("2026-06-19 04:00:00")
for symbol in ["600519.SH", "00700.HK", "AAPL.US"]:
    print(symbol, market_time(symbol, stamp))
~~~

这个毫秒换算后，`600519.SH` 和 `00700.HK` 都是 `2026-06-18 15:00:00`，`AAPL.US` 是 `2026-06-18 03:00:00`。反过来，纽约 2026-06-18 16:00 的毫秒是 `1781812800000`，按上海时区看已经是 2026-06-19 04:00。多市场放在同一张表里时，每行用自己的市场时间，不要统一换成 UTC 或某一个市场的时间再比较日期。

快照大约每 3 秒刷新一次，所以同一只标的连续两次取到的 `timestamp` 可能相同。换算出来的时间是这条快照的行情时间，不是请求发出的时间。

## 问答

**问：能不能用快照的 region 字段选时区？**

答：`region` 的取值是 `CN`、`US`、`HK`，也能区分市场。本文按代码后缀选择，和 SDK 显示 K 线日期的方式一致。两种方式选一种，在项目里统一使用。

**问：timestamp 缺失时怎么办？**

答：这一行的市场时间留空，保留其他字段。不要用当前时间代替。

> 字段见 [获取实时行情](https://docs.quantdash.net/zh-hans/api-reference/%E5%AE%9E%E6%97%B6%E8%A1%8C%E6%83%85/%E8%8E%B7%E5%8F%96%E5%AE%9E%E6%97%B6%E8%A1%8C%E6%83%85.md)。示例毫秒只用于演示时区换算。
