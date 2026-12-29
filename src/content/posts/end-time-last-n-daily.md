---
title: "用 end_time 和 count 取截止某日的最近 N 根日线"
description: "用 klines.get 的 end_time 与 count 组合，取截止到某个市场时区日历日末的最近 N 根日线。含该日时终点用当日 23:59:59.999，不用 UTC 零点代替。"
date: "2026-12-12"
category: "接口教程"
tags: ["K线", "时间戳", "Python SDK"]
---

有时只要“截止某日最近 5 根日线”，不必再拉一整段再本地切片。`klines.get` 支持 `end_time` 与 `count` 一起用：按结束时刻往前取，最多 `count` 根。

## 含该日时，终点用当日末

`end_time` 是毫秒，闭区间。`count` 默认 100，最大 10000。日线周期是 `1d`，省略 `period` 时 OpenAPI 默认也是 `1d`。为了写清楚，仍然显式传入。不传 `adjust` 时得到前复权；要对齐不复权价格就写 `adjust="none"`。

端点按代码后缀对应的市场时区对齐交易日。A 股用 `Asia/Shanghai`。标题里的“截止某日”若要包含该日历日，终点取该日末 `23:59:59.999`，与 [复权参数和毫秒时间戳](/posts/kline-adjust-and-timestamps/) 里用当日 `23:59` 作为含当日终点的写法一致，只是把秒与毫秒写满。不要用该日零点，也不要用 UTC 零点代替。

下面的结束时刻是上海时区 2026-06-01 23:59:59.999，用来演示写法，不是某次返回。

~~~python
import os
from datetime import datetime
from zoneinfo import ZoneInfo
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
end = int(
    datetime(
        2026, 6, 1, 23, 59, 59, 999000,
        tzinfo=ZoneInfo("Asia/Shanghai"),
    ).timestamp()
    * 1000
)
frame = qd.klines.get(
    "600519.SH",
    period="1d",
    count=5,
    end_time=end,
    adjust="none",
    to_dataframe=True,
)
rows = frame.to_dict("records")
~~~

返回根数可以少于 5。上市更晚、区间内交易日更少，或请求失败时，都不要用空值去补成 5 根。接到数据后，先看返回里的 `timestamp` 和 `trade_date`，再固定切分方式。

## 只保留时间戳不超过终点的行

本地再按 `timestamp` 过滤一次，丢掉严格大于 `end_time` 的行，并按时间升序。这样展示的序列与闭区间一致。

下面五根是构造的，用来看截取，不是接口返回。

~~~python
def last_n_on_or_before(
    rows: list[dict],
    end_ms: int,
    n: int,
) -> list[dict]:
    """留下 timestamp <= end_ms 的行，再取时间最晚的 n 根，升序返回。"""
    kept = [row for row in rows if row["timestamp"] <= end_ms]
    kept.sort(key=lambda row: row["timestamp"])
    if n <= 0:
        return []
    return kept[-n:]


sample = [{"timestamp": t} for t in (500, 100, 400, 200, 300)]
last_two = last_n_on_or_before(sample, end_ms=400, n=2)
assert [r["timestamp"] for r in last_two] == [300, 400]
assert last_n_on_or_before(sample, 99, 2) == []
~~~

若只要一段闭区间的日线，也可以同时传 `start_time` 和 `end_time`。两种写法不要混成“既说最近 N 根、又说必须铺满整月”。

## 问答

**问：为什么不用当天 00:00:00 做 end_time？**

答：闭区间下，零点可能早于该日日 K 的 `timestamp`，会漏掉当天。要含该日历日，用市场时区的当日末（本文为 `23:59:59.999`）。不要把 15:00 写死成接口约定。

**问：count=5 却只回来 3 根怎么办？**

答：按实际返回使用。不要用更早的价格或空字典补成 5 根。

> 参数见 [获取 K 线数据](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E8%8E%B7%E5%8F%96k%E7%BA%BF%E6%95%B0%E6%8D%AE.md)。时区与区间端点见 [复权参数和毫秒时间戳](/posts/kline-adjust-and-timestamps/)。示例日期不是行情。
