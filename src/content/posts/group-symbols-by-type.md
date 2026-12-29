---
title: 按标的类型和地区整理一份自选
description: 用标的元数据的 region 和 type 把自选分组。请求了但没有返回的代码单独列出。
date: 2026-11-29
category: 接口教程
tags: [元数据, 标的类型, Python SDK]
---
同一份自选里可以同时有股票、ETF，以及沪深、港股、美股。取行情之前，先用元数据把它们分开。`region` 是 `CN`、`US`、`HK`。`type` 是 `stock`、`etf`、`index`、`bond`、`fund`、`futures`、`options`、`other`。这两个字段是每条记录必有的。上市日过滤和最小变动价位是别的用法，这里不碰。

## 列表请求返回列表

```python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
requested = ["600519.SH", "510300.SH", "00700.HK", "AAPL.US"]
records = qd.instruments.get(requested)
```

传入一个字符串时，返回一条记录；没有这条记录时得到空字典。传入列表时，返回记录列表。代码很多时用 `instruments.batch`，默认每 200 只一组。返回里没有的代码，用请求列表减掉已经出现的 `symbol`。

## 按地区和类型分组

下面四条是构造的，用来看分组，不是接口返回。

```python
def group_symbols(records: list[dict], requested: list[str]) -> dict:
    """按 region 和 type 分组。请求了但没有返回的代码放进 missing。"""
    found = []
    groups: dict[tuple[str, str], list[str]] = {}
    for record in records:
        symbol = record.get("symbol")
        region = record.get("region")
        kind = record.get("type")
        if not symbol or not region or not kind:
            continue
        found.append(symbol)
        groups.setdefault((region, kind), []).append(symbol)
    missing = [symbol for symbol in requested if symbol not in found]
    return {"missing": missing, "groups": groups}


sample = [
    {"symbol": "A", "region": "CN", "type": "stock"},
    {"symbol": "B", "region": "CN", "type": "etf"},
    {"symbol": "C", "region": "US", "type": "stock"},
    {"symbol": "D", "region": "HK"},
]
grouped = group_symbols(sample, ["A", "B", "C", "D", "E"])
assert grouped["groups"][("CN", "stock")] == ["A"]
assert grouped["groups"][("CN", "etf")] == ["B"]
assert grouped["missing"] == ["D", "E"]
```

`("CN", "stock")` 和 `("CN", "etf")` 是两组。缺了 `region` 或 `type` 的记录不进组，对应代码仍会出现在 `missing` 里，避免把它悄悄算进某一类。

分组之后，再按组去取 K 线或快照。股票和 ETF 可以分开保存，地区不同的标的不要先合成同一个毫秒区间。

## 问答

**问：type 是 stock，是不是就一定在 CN_Stock 这个标的池里？**

答：不是。`type` 是这只标的自己的类型。`CN_Stock` 是当前 A 股标的池，两者不是同一个字段。

**问：返回条数比请求少，能不能把少掉的代码当成 other？**

答：不能。少掉的代码放进 `missing`。只有返回记录里的 `type` 才用来分组。

> 字段见 [获取标的元数据](https://docs.quantdash.net/zh-hans/api-reference/基础信息/获取标的元数据.md)。示例记录不是行情。
