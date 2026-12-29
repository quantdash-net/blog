---
title: "用分时接口取 5 分钟周期"
description: "在 klines.intraday 上显式传入 period=5m 与 count，整理当日 5 分钟分时片段。不要把它写成历史分钟线，也不要默认成 1 分钟。"
date: "2026-12-16"
category: "接口教程"
tags: ["分时", "分钟线", "Python SDK"]
---

`klines.intraday` 默认常按 1 分钟理解，但接口支持传入分钟周期。下面显式写成 `period="5m"`，取当日 5 分钟分时片段。历史分钟线见 [用 klines.get 取历史分钟线](/posts/historical-minute-klines/)；1 分钟片段的开高低收见 [把拿到的当日分时收成一段区间](/posts/intraday-session-range/)。

## 显式传入 period 和 count

分时 `period` 的枚举包括 `1m`、`5m`、`10m`、`15m`、`30m`、`60m`。本文只用 `5m`。`count` 是最多返回的根数，默认 100，最大 10000，这里显式传入。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
frame = qd.klines.intraday(
    "600519.SH",
    period="5m",
    count=8,
    to_dataframe=True,
)
rows = frame.to_dict("records")
~~~

返回属于当天的分时片段，不是已经走完的全天，也不是跨日的历史分钟线。盘中再取一次，末尾几根可能已经更新。

## 整理时间与收盘价

按 `timestamp` 升序，取出 `trade_time`、`close`、`volume`。缺字段的行对应列留空，不用 `0` 代替成交量。

下面三根是构造的，用来看整理，不是接口返回。

~~~python
def intraday_5m_table(rows: list[dict]) -> list[dict]:
    """整理 5 分钟分时片段的时间、收盘价和成交量。"""
    ordered = sorted(rows, key=lambda row: row["timestamp"])
    out = []
    for row in ordered:
        out.append(
            {
                "trade_time": row.get("trade_time"),
                "close": row.get("close"),
                "volume": row.get("volume"),
            }
        )
    return out


sample_rows = [
    {"timestamp": 1, "trade_time": "2026-12-16 14:50:00", "close": 1514.15, "volume": 1046},
    {"timestamp": 2, "trade_time": "2026-12-16 14:55:00", "close": 1513.37, "volume": 545},
    {"timestamp": 3, "trade_time": "2026-12-16 15:00:00", "close": 1514.02, "volume": 1469},
]
for row in intraday_5m_table(sample_rows):
    print(row)
~~~

`count=8` 只表示最多 8 根。开盘不久或权限与交易时段影响下，实际可能更短。不要把短片段补成完整交易日。

## 问答

问：5 分钟分时和 klines.get 的 period=5m 有什么不同？

答：`intraday` 面向当日分时；`klines.get` 的分钟周期面向历史分钟 K 线。本文只用 `intraday`。历史分钟周期枚举里没有 `10m`，分时枚举里有，两边不要混用。

问：能不能写成 period=5M？

答：不要。分钟周期用小写 `m`。大写 `1M` 是月线，属于日线类周期，不能写进分时接口冒充 5 分钟。

> 参数见 [获取日内分时数据](https://docs.quantdash.net/zh-hans/api-reference/%E6%97%A5%E5%86%85%E5%88%86%E6%97%B6/%E8%8E%B7%E5%8F%96%E6%97%A5%E5%86%85%E5%88%86%E6%97%B6%E6%95%B0%E6%8D%AE.md)。示例时间不是行情。
