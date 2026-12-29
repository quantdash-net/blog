---
title: "用快照里的换手率整理一张表"
description: "从 quotes 快照的 ext.turnover_rate 读取换手率，缺字段留空，不用 0 代替，也不把它当成成交量。"
date: "2026-12-12"
category: "接口教程"
tags: ["实时行情", "换手率", "Python SDK"]
---

快照扩展字段里有 `turnover_rate`。文档写明它是换手率，用小数表示。下面只做一件事：把自选快照收成一张带换手率的表。缺了这一列就留空，不要写成 0，也不要用成交量去冒充。

## 先按代码取快照

自选传 `symbols`。全市场换手率用 `universes`，两种参数不要放进同一次 `quotes.get`。这里用自选。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
watch = ["600519.SH", "000001.SZ", "510300.SH"]
frame = qd.quotes.get(symbols=watch, to_dataframe=True)
rows = frame.to_dict("records")
~~~

`to_dataframe=True` 时，SDK 0.1.0 会把扩展字段展平成 `ext.` 开头的列，例如 `ext.turnover_rate`，嵌套的 `ext` 字典不再保留。读表时用 `ext.turnover_rate`。若拿到的是未展平的字典列表，换手率在 `ext` 字典的 `turnover_rate` 字段里，即 `ext["turnover_rate"]`。快照大约每 3 秒刷新一次。

## 小数换手率，缺了就留空

`turnover_rate` 是小数。`0.01` 表示 1%。展示成百分点时再乘 100。字段缺失或值为 `None` 时，这一格留空。不要用 `volume` 或 `amount` 去除以股本去“补”换手率——那是另一套本地估算，本文不做。

下面三行是构造的，用来看缺字段，不是某次快照。

~~~python
import math


def turnover_table(rows: list[dict]) -> list[dict]:
    """整理换手率。缺字段留空，不把 0 当成缺失填充。"""
    out = []
    for row in rows:
        rate = None
        if "ext.turnover_rate" in row and row["ext.turnover_rate"] is not None:
            rate = row["ext.turnover_rate"]
        else:
            ext = row.get("ext") or {}
            if ext.get("turnover_rate") is not None:
                rate = ext["turnover_rate"]
        points = None
        if isinstance(rate, (int, float)) and math.isfinite(rate):
            points = round(rate * 100, 2)
        out.append({
            "symbol": row.get("symbol"),
            "last_price": row.get("last_price"),
            "turnover_rate_points": points,
        })
    return out


sample = [
    {"symbol": "A", "ext.turnover_rate": 0.0123},
    {"symbol": "B", "ext": {"turnover_rate": 0.0}},
    {"symbol": "C", "ext.turnover_rate": float("nan")},
]
assert [r["turnover_rate_points"] for r in turnover_table(sample)] == [1.23, 0.0, None]
~~~

函数兼容展平列与嵌套 `ext` 两种形状；正文路径以 `to_dataframe=True` 的 `ext.turnover_rate` 为准。DataFrame 的缺失值可能变成 `NaN`，直接乘 100 仍是 `NaN`。这里把它和缺字段都转成 `None`，同时保留实际的零换手率。

流通股本和总股本在标的元数据里，见 [用流通股本和总股本整理一张股本表](/posts/share-capital-table/)。那篇不计算换手率；这篇也不去读股本。

## 问答

**问：换手率和成交量可以互相换算吗？**

答：本文不换算。`turnover_rate` 有就用，没有就留空。不要用 `volume` 冒充换手率。

**问：返回里没有 ext.turnover_rate，是不是表示换手率是 0？**

答：不是。没有该字段，就留空。0 只有在字段存在且值就是 0 时才写。

> 字段见 [获取实时行情](https://docs.quantdash.net/zh-hans/api-reference/%E5%AE%9E%E6%97%B6%E8%A1%8C%E6%83%85/%E8%8E%B7%E5%8F%96%E5%AE%9E%E6%97%B6%E8%A1%8C%E6%83%85.md)。示例行不是行情。
