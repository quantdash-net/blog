---
title: "用日线高低收算 14 日 ATR"
description: "用 True Range 的 14 根简单平均计算 ATR。说明它和 Wilder 平滑不是同一个数，并写明窗口不足时怎么留空。"
date: "2026-12-16"
category: "量化实战"
tags: ["ATR", "K线", "波动率", "Python SDK"]
---

ATR 用来看价格波动有多宽。接口不直接返回 ATR，需要用日线的最高价、最低价和收盘价在本地计算。日线用 `klines.get(..., period="1d", adjust="forward")`。先固定复权，再算。RSI 见 [用日线收盘价算 14 日简单平均 RSI](/posts/daily-rsi/)；布林带见 [用日线收盘价算 20 日布林带](/posts/bollinger-close/)。

## True Range 和简单平均

每一根（从第二根起）的 True Range 取下面三个数的最大值：

- 当日最高价 − 当日最低价
- |当日最高价 − 前一日收盘价|
- |当日最低价 − 前一日收盘价|

14 日 ATR 是最近 14 个 True Range 的简单算术平均。Wilder ATR 会把更早的平均值平滑进当前一根，和简单平均不是同一个数。本文用简单平均。

边界：

- 还没有前一日收盘价：这一根没有 True Range。
- True Range 还不满 14 个：ATR 留空。
- 满 14 个之后，按简单平均，保留四位小数。

## 构造示例

下面的高低收是构造的示例，不是某次 `klines.get` 的返回。共 16 根，因此前 14 个位置的 ATR 为空，末两根才有值。

~~~python
def atr_14(
    highs: list[float],
    lows: list[float],
    closes: list[float],
) -> list[float | None]:
    """14 根 True Range 的简单平均 ATR。不足留空。"""
    if not (len(highs) == len(lows) == len(closes)):
        raise ValueError("highs、lows、closes 长度必须一致")
    if not closes:
        return []
    out: list[float | None] = [None]
    trs: list[float] = []
    for i in range(1, len(closes)):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
        if len(trs) < 14:
            out.append(None)
        else:
            out.append(round(sum(trs[-14:]) / 14, 4))
    return out


sample_highs = [
    10.0, 10.5, 10.2, 10.8, 11.0, 10.9, 11.2, 11.5,
    11.1, 11.4, 11.8, 11.6, 12.0, 11.9, 12.2, 12.1,
]
sample_lows = [
    9.5, 9.8, 9.7, 10.0, 10.2, 10.1, 10.5, 10.8,
    10.4, 10.7, 11.0, 11.1, 11.3, 11.2, 11.5, 11.6,
]
sample_closes = [
    9.8, 10.0, 10.1, 10.5, 10.6, 10.7, 11.0, 11.2,
    10.9, 11.3, 11.5, 11.4, 11.7, 11.8, 12.0, 11.9,
]
values = atr_14(sample_highs, sample_lows, sample_closes)
assert values == [None] * 14 + [0.7071, 0.6929]
assert atr_14([], [], []) == []
print(values[-2:])
~~~

按上面的定义跑一遍，结果是前 14 个 `None`，随后两根为 `0.7071` 与 `0.6929`。

## 接到日线后再算

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
frame = qd.klines.get(
    "600519.SH",
    period="1d",
    count=40,
    adjust="forward",
    to_dataframe=True,
)
frame["atr14"] = atr_14(
    frame["high"].tolist(),
    frame["low"].tolist(),
    frame["close"].tolist(),
)
~~~

`count=40` 让末尾有一段已经满 14 个 True Range 的结果。换 `adjust` 会改高低收，ATR 也会变。文件名里写上 `forward`。

## 问答

问：ATR 是接口返回的字段吗？

答：不是。接口给 OHLCV。这里用最高价、最低价和收盘价在本地计算。

问：为什么开头有很多空值？

答：第一根没有前收，算不出 True Range；之后还要攒满 14 个 True Range。不满就留空，不要用 0 去填。

> 日线参数见 [获取 K 线数据](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E8%8E%B7%E5%8F%96k%E7%BA%BF%E6%95%B0%E6%8D%AE.md)。示例高低收不是行情，结果也不构成投资建议。
