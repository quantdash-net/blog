---
title: "用当日分时算一段 VWAP"
description: "显式传入分时 count，再按文档示例用累计成交额和累计成交量计算 VWAP。结果属于这次返回的片段，不是已经走完的全天。"
date: "2026-12-12"
category: "量化实战"
tags: ["日内分时", "VWAP", "Python SDK"]
---

文档示例里有一条日内 VWAP：用分时返回的 `amount` 和 `volume`，按累计成交额除以累计成交量再除以 100。下面按同一算式处理这一次返回的片段。`count` 可省略，默认最多取 100 根。这里显式指定上限；不要把片段当成整段交易日。

## 显式传入 count

[分时接口](https://docs.quantdash.net/zh-hans/api-reference/%E6%97%A5%E5%86%85%E5%88%86%E6%97%B6/%E8%8E%B7%E5%8F%96%E6%97%A5%E5%86%85%E5%88%86%E6%97%B6%E6%95%B0%E6%8D%AE.md) 把 `count` 定义成最大返回条数，默认 100，最大 10000。周期默认 `1m`，也可用 `5m`、`10m`、`15m`、`30m`、`60m`。分钟线在简介里标注为 A 股，例子用沪深代码。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
frame = qd.klines.intraday(
    "600519.SH",
    period="1m",
    count=10000,
    to_dataframe=True,
)
bars = frame.to_dict("records")
~~~

`count=10000` 只表示最多 10000 根。盘前、盘中或当天分钟数更少时，列表会更短。分时片段怎么收成开高低收，见 [把拿到的当日分时收成一段区间](/posts/intraday-session-range/)。这里只算 VWAP。

## 按时间累计

先按 `timestamp` 升序。对每一根计算到该根为止的累计 `amount` 与累计 `volume`。文档示例的算式是：

`累计 amount / (累计 volume * 100)`

累计成交量为 0 时，这一根的 VWAP 留空，不要除以 0。下面四根是构造的，用来看累计，不是接口返回。

~~~python
def running_vwap(rows: list[dict]) -> list[dict]:
    """按文档示例算式给出每根的累计 VWAP。空列表返回空列表。"""
    ordered = sorted(rows, key=lambda row: row["timestamp"])
    out = []
    cum_amount = 0.0
    cum_volume = 0.0
    for row in ordered:
        cum_amount += float(row["amount"])
        cum_volume += float(row["volume"])
        vwap = None
        if cum_volume != 0:
            vwap = round(cum_amount / (cum_volume * 100), 2)
        out.append({
            "timestamp": row["timestamp"],
            "close": row["close"],
            "vwap": vwap,
        })
    return out


# 构造数据。第一分钟无成交，第四分钟沿用已有累计值。
sample = [
    {"timestamp": 100, "amount": 0, "volume": 0, "close": 10},
    {"timestamp": 200, "amount": 2000, "volume": 2, "close": 10},
    {"timestamp": 300, "amount": 1300, "volume": 1, "close": 13},
    {"timestamp": 400, "amount": 0, "volume": 0, "close": 13},
]
assert [r["vwap"] for r in running_vwap(sample)] == [None, 10.0, 11.0, 11.0]
~~~

最后一根的 `vwap` 只概括这次返回片段的累计，不是已经收盘的日均价。盘中还会随新的分钟线更新。

## 问答

**问：传了 count=10000，算出来的是不是全天 VWAP？**

答：不是。它是这次返回片段的累计。片段更短时，VWAP 也只覆盖已返回的那些分钟。

**问：为什么公式里要乘 100？**

这个例子沿用 SDK 文档中沪市股票的换算方式，假设成交量以手计、每手 100 股，成交额以元计。如果数据已经用股计量，分母就不应再乘 100。

可以逐根检查成交均价是否接近该分钟的高低价区间。遇到超出区间的记录，先检查单位、成交量取整和字段口径，保留异常记录待核对。不要只根据累计结果看起来接近股价就认定每一根都准确。

> 示例算式见 [示例代码](https://docs.quantdash.net/zh-Hans/sdk/python-examples)。参数见 [获取日内分时数据](https://docs.quantdash.net/zh-hans/api-reference/%E6%97%A5%E5%86%85%E5%88%86%E6%97%B6/%E8%8E%B7%E5%8F%96%E6%97%A5%E5%86%85%E5%88%86%E6%97%B6%E6%95%B0%E6%8D%AE.md)。示例分钟不是行情。
