---
title: "用批量五档分别加总买卖五档挂单量"
description: "用 depth.batch 一次取多只标的的五档盘口，分别加总买五档和卖五档的挂单量，并在两侧都大于 0 时算买卖量比。"
date: "2026-12-15"
category: "接口教程"
tags: ["五档盘口", "批量接口", "Python SDK"]
---

盘中看一组自选的盘口时，有时关心的不是买一和卖一相差多少，而是买卖两侧各挂了多少量。我们的五档盘口会返回买五档和卖五档各自的价格与数量。下面用 `depth.batch` 一次取回多只标的的盘口，再把每只标的的买五档数量、卖五档数量分别加总。买一、卖一和价差的取法见 [用五档盘口看买一和卖一](/posts/five-level-spread/)。

## 一次取多只标的的盘口

`depth.batch` 接收代码列表，返回以代码为键的字典。每只标的的字典里有 `bid_prices`、`bid_volumes`、`ask_prices`、`ask_volumes`。文档写明买入价按买 1 到买 5 降序排列，卖出价按卖 1 到卖 5 升序排列，数量数组与价格数组按下标对应。

~~~python
import os
from quantdash import QuantDash, PermissionError as QuantDashPermissionError

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
requested = ["600519.SH", "000001.SZ", "600000.SH"]
try:
    books = qd.depth.batch(requested)
except QuantDashPermissionError:
    books = None
    print("当前 Key 无法查询批量五档，请在控制台核对接口权限。")
~~~

用同一把 Key 核验时，单只 `depth.get` 返回了五档，批量 `depth.batch` 返回 HTTP 403。两种调用需要分别确认权限。示例把权限不足记为 `None`，此时停止处理，不要把整批记成零挂单或缺代码。

只有成功取得字典后，才检查哪些代码没有返回。下方计算用构造数据，可以单独运行，无需 Key。

## 两侧分别加总

对每只标的，把 `bid_volumes` 的各项相加得到买五档合计，把 `ask_volumes` 的各项相加得到卖五档合计。数量为 0 的档位照样参与加总，不删档。某一侧是空数组时，这一侧的合计留空。两侧合计都大于 0 时，再算买五档合计除以卖五档合计；否则这个比值留空，避免除以 0。

下面两只标的的盘口是构造的，用来看加总，不是接口返回。

~~~python
def level_volume_summary(books: dict[str, dict], requested: list[str]) -> dict:
    """分别加总买卖五档挂单量。缺代码进 missing，空的一侧合计留空。"""
    missing = [symbol for symbol in requested if symbol not in books]
    rows = []
    for symbol in requested:
        if symbol not in books:
            continue
        book = books[symbol]
        bids = book.get("bid_volumes") or []
        asks = book.get("ask_volumes") or []
        bid_sum = sum(bids) if bids else None
        ask_sum = sum(asks) if asks else None
        ratio = None
        if bid_sum is not None and ask_sum is not None and bid_sum > 0 and ask_sum > 0:
            ratio = round(bid_sum / ask_sum, 2)
        rows.append(
            {
                "symbol": symbol,
                "bid_levels": len(bids),
                "ask_levels": len(asks),
                "bid_volume_sum": bid_sum,
                "ask_volume_sum": ask_sum,
                "bid_ask_ratio": ratio,
            }
        )
    return {"missing": missing, "rows": rows}


sample_books = {
    "600519.SH": {
        "bid_volumes": [120, 80, 60, 40, 20],
        "ask_volumes": [50, 70, 30, 0, 10],
    },
    "000001.SZ": {
        "bid_volumes": [300, 200, 100, 50, 50],
        "ask_volumes": [],
    },
}
result = level_volume_summary(sample_books, ["600519.SH", "000001.SZ", "600000.SH"])
assert result["missing"] == ["600000.SH"]
assert result["rows"][0]["bid_ask_ratio"] == 2.0
assert result["rows"][1]["bid_ask_ratio"] is None
print(result)
~~~

构造示例里，`600519.SH` 的买五档合计是 320，卖五档合计是 160，比值是 2.0。`000001.SZ` 的卖出数量是空数组，卖五档合计和比值都留空。`600000.SH` 没有返回，放进 `missing`。

挂单量照接口返回的数值加总，不换算成手或股。这个比值只描述这一次盘口里两侧五档挂单量的比例，不是成交量，也不是行情软件里的委比。

## 问答

**问：返回的档位少于五档怎么办？**

答：按实际返回的档位加总，并在 `bid_levels`、`ask_levels` 里记下档数。不要用 0 补足到五档。

**问：这个比值能不能代替成交量？**

答：不能。它是盘口上挂着的委托量之比，和已经成交的 `volume` 是两回事。

> 字段见 [批量获取市场深度（五档行情）](https://docs.quantdash.net/zh-hans/api-reference/%E5%AE%9E%E6%97%B6%E8%A1%8C%E6%83%85/%E6%89%B9%E9%87%8F%E8%8E%B7%E5%8F%96%E5%B8%82%E5%9C%BA%E6%B7%B1%E5%BA%A6%EF%BC%88%E4%BA%94%E6%A1%A3%E8%A1%8C%E6%83%85%EF%BC%89.md)。示例盘口不是行情，也不构成投资建议。
