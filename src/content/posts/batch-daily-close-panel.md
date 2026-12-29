---
title: 把一批日线收成按交易日对齐的收盘价表
description: 用 klines.batch 一次取多只标的的日线，再按 trade_date 对齐收盘价。缺代码、缺日期留空，不补价格。
date: 2026-11-29
category: 接口教程
tags: [K线, 批量接口, Python SDK]
---
自选里有多只标的时，逐只调用 `klines.get` 会把同一段日线拆成多次请求。`klines.batch` 一次取回一个字典，键是代码，值是这只标的的 K 线。下面把这些收盘价收成一张按交易日对齐的表。

## 请求时写明口径

周期、条数和复权都显式传入。日线周期是 `1d`。`count` 是每只标的最多返回的根数，接口默认 100，最大 10000。不传 `adjust` 时得到前复权，要对齐不复权价格就写 `adjust="none"`。代码很多时，SDK 0.1.0 默认每 100 只一组、最多 5 组同时请求。

```python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
requested = ["600519.SH", "000001.SZ", "510300.SH"]
frames = qd.klines.batch(
    requested,
    period="1d",
    count=20,
    adjust="none",
    to_dataframe=True,
)
bars = {symbol: frame.to_dict("records") for symbol, frame in frames.items()}
```

`to_dataframe=True` 时，每个值是一张表，里面有 `trade_date` 和 `close`。返回字典里没有的代码，表示这次没有拿到这只标的，不要用上一只的价格填上。

## 对齐时缺日期留空

下面三组日期和价格是构造的，用来看对齐，不是接口返回。

```python
def close_panel(bars_by_symbol: dict[str, list[dict]], requested: list[str]) -> dict:
    """按交易日对齐收盘价。缺代码放进 missing，缺日期留空。"""
    missing = [symbol for symbol in requested if symbol not in bars_by_symbol]
    present = [symbol for symbol in requested if symbol in bars_by_symbol]
    dates = sorted({
        row["trade_date"]
        for symbol in present
        for row in bars_by_symbol[symbol]
    })
    rows = []
    for trade_date in dates:
        row = {"trade_date": trade_date}
        for symbol in present:
            closes = [
                bar["close"]
                for bar in bars_by_symbol[symbol]
                if bar["trade_date"] == trade_date
            ]
            row[symbol] = closes[-1] if closes else None
        rows.append(row)
    return {"missing": missing, "rows": rows}


sample = {
    "A": [{"trade_date": "2026-05-06", "close": 10},
          {"trade_date": "2026-05-07", "close": 11}],
    "B": [{"trade_date": "2026-05-07", "close": 20}],
    "C": [],
}
panel = close_panel(sample, ["A", "B", "C", "D"])
assert panel["missing"] == ["D"]
assert panel["rows"][0] == {"trade_date": "2026-05-06", "A": 10, "B": None, "C": None}
assert panel["rows"][1]["B"] == 20
```

B 只缺第一天，C 返回了空表，D 连代码都没返回。前两种在面板里留空，D 单独记在 `missing`。不要用前一天的收盘价填空。同一天有多行时，保留最后一行的 `close`。

## 问答

**问：返回的字典比请求列表短怎么办？**

答：短出来的代码放进 `missing`。这一列不要出现在表里，也不要用 0 当作收盘价。

**问：每只标的的根数不一样，能不能把表补成同样长度？**

答：对齐只补空值。没有那根 K 线，就留空。用前值填充会把没交易的日期写成有价格。

> 批量参数见 [批量获取 K 线](https://docs.quantdash.net/zh-hans/api-reference/k线数据/批量获取k线数据.md)。示例日期和价格不是行情。
