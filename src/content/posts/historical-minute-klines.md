---
title: "用 klines.get 取历史分钟线"
description: "用 klines.get 的分钟周期（如 1m、5m）取历史分钟 K 线，并与当日分时接口区分开。需要分钟 K 线权限，count 显式传入。"
date: "2026-12-16"
category: "接口教程"
tags: ["K线", "分钟线", "Python SDK"]
---

当日分时用 `klines.intraday`。若要的是历史分钟 K 线，应走 `klines.get`，并把 `period` 写成分钟周期。两者不要混用。当日分时片段见 [把拿到的当日分时收成一段区间](/posts/intraday-session-range/)；分时 VWAP 见 [用当日分时算一段 VWAP](/posts/intraday-vwap/)。

## 分钟周期写在 period 上

分钟周期包括 `1m`、`5m`、`15m`、`30m`、`60m`。注意 `1m` 是 1 分钟，`1M` 是月线，大小写不要写混。分钟周期需要分钟 K 线权限；日/周/月/季/年需要日 K 权限。

`count` 是最多返回的根数，默认 100，最大 10000，这里显式传入。不传 `adjust` 时得到前复权。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
frame = qd.klines.get(
    "600519.SH",
    period="1m",
    count=5,
    to_dataframe=True,
)
rows = frame.to_dict("records")
~~~

返回里通常有 `trade_time`、`open`、`high`、`low`、`close`、`volume`、`amount`。先按 `timestamp` 升序再使用。

## 和当日分时的差别

| 需求 | 接口 | 说明 |
| --- | --- | --- |
| 只要当天的分钟序列 | `klines.intraday` | 面向当日分时 |
| 要历史分钟 K 线 | `klines.get` + 分钟 `period` | 面向历史分钟周期 |

不要把 `intraday` 的返回当成多日历史分钟线，也不要把 `klines.get(period="1m")` 的片段说成“已经走完的全天分时”。`count=5` 只表示最多 5 根，实际可能更短。

下面三根是构造的，用来看字段，不是接口返回。

~~~python
def minute_rows(rows: list[dict]) -> list[dict]:
    """按时间升序整理分钟线的时间与收盘价。"""
    ordered = sorted(rows, key=lambda row: row["timestamp"])
    return [
        {
            "trade_time": row.get("trade_time"),
            "close": row.get("close"),
            "volume": row.get("volume"),
        }
        for row in ordered
    ]


sample_rows = [
    {"timestamp": 3, "trade_time": "2026-12-16 14:58:00", "close": 1513.75, "volume": 0},
    {"timestamp": 1, "trade_time": "2026-12-16 14:56:00", "close": 1514.00, "volume": 12},
    {"timestamp": 2, "trade_time": "2026-12-16 14:57:00", "close": 1513.80, "volume": 8},
]
for row in minute_rows(sample_rows):
    print(row)
~~~

## 问答

问：没有分钟 K 权限会怎样？

答：请求会失败。按返回的错误处理，不要改写成日线去冒充分钟线。

问：能不能同时传 start_time 取某一天的历史分钟线？

答：可以按文档给 `start_time` / `end_time`。端点仍按市场时区对齐。本文示例只用 `count` 取最近几根，便于先跑通。

> 参数见 [获取 K 线数据](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E8%8E%B7%E5%8F%96k%E7%BA%BF%E6%95%B0%E6%8D%AE.md)。当日分时见 [获取日内分时数据](https://docs.quantdash.net/zh-hans/api-reference/%E6%97%A5%E5%86%85%E5%88%86%E6%97%B6/%E8%8E%B7%E5%8F%96%E6%97%A5%E5%86%85%E5%88%86%E6%97%B6%E6%95%B0%E6%8D%AE.md)。
