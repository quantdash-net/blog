---
title: 一次取出多只标的分时里的最后一根
description: 用 klines.intraday_batch 显式传入 count，再取每只标的返回片段里时间最晚的一根。缺代码和空片段分开记。
date: 2026-11-29
category: 接口教程
tags: [日内分时, 批量接口, Python SDK]
---
盘中要看的往往是自选里每一只走到了返回片段的哪一根，而不是再存完全部分钟。`klines.intraday_batch` 一次返回多只标的的当日分钟线，结果是以代码为键的字典。单只标的怎么把整段收成四个数，见 [把拿到的当日分时收成一段区间](/posts/intraday-session-range/)。这里只取每只的最后一根。

## 显式传入 count

[批量分时](https://docs.quantdash.net/zh-hans/api-reference/日内分时/批量获取日内分时数据.md) 把 `count` 定义成最大返回条数，默认 100，最大 10000。周期默认 `1m`，也可用 `5m`、`10m`、`15m`、`30m`、`60m`。分钟线在简介里标注为 A 股，例子用沪深代码。SDK 0.1.0 默认每 100 只一组。要明确每只最多拿多少根，就传入 `count`。

```python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
requested = ["600519.SH", "000001.SZ", "510300.SH"]
frames = qd.klines.intraday_batch(
    requested,
    period="1m",
    count=10000,
    to_dataframe=True,
)
bars = {symbol: frame.to_dict("records") for symbol, frame in frames.items()}
```

`count=10000` 只表示每只最多 10000 根。盘前、盘中或当天分钟数更少时，列表会更短。字典里没有的代码，是这次没有这只标的的片段。

## 最后一根属于这次返回

按 `timestamp` 取最大的那根。它是这次返回片段的终点，不是已经收盘的日 K。列表为空时，这只标的没有可显示的分钟，收盘价留空。

下面的分钟是构造的，用来看谁是最后一根，不是接口返回。

```python
def last_bars(bars_by_symbol: dict[str, list[dict]], requested: list[str]) -> dict:
    """每只标的取时间最晚的一根。缺代码与空片段分开。"""
    missing = [symbol for symbol in requested if symbol not in bars_by_symbol]
    rows = []
    for symbol in requested:
        bars = bars_by_symbol.get(symbol)
        if bars is None:
            continue
        if not bars:
            rows.append({"symbol": symbol, "timestamp": None, "close": None, "bars": 0})
            continue
        last = max(bars, key=lambda bar: bar["timestamp"])
        rows.append({
            "symbol": symbol,
            "timestamp": last["timestamp"],
            "close": last["close"],
            "bars": len(bars),
        })
    return {"missing": missing, "rows": rows}


sample = {"A": [{"timestamp": 200, "close": 11}, {"timestamp": 100, "close": 10}], "B": []}
latest = last_bars(sample, ["A", "B", "C"])
assert latest["rows"][0]["close"] == 11
assert latest["rows"][1]["bars"] == 0
assert latest["missing"] == ["C"]
```

`bars` 小于传入的 `count`，只说明这只标的没有拿满上限。盘中最晚一根还会随当日分钟线更新。快照大约每 3 秒刷新一次，说的是 `quotes`，不是这批分时的最后一根。

## 问答

**问：传入 count=10000 之后，最后一根是不是当天收盘价？**

答：不是。它只是这次返回片段里时间最晚的 `close`。日 K 收盘用 `klines.get(period="1d")`。

**问：某只代码没有出现，和出现了但分钟列表为空一样吗？**

答：不一样。没有键，放进 `missing`。键在而列表为空，行还在，时间和价格留空。

> 参数见 [批量获取日内分时数据](https://docs.quantdash.net/zh-hans/api-reference/日内分时/批量获取日内分时数据.md)。示例分钟不是行情。
