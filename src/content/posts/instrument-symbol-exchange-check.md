---
title: "用标的元数据核对代码后缀和交易所是否一致"
description: "读取 instruments 返回的 symbol、code 和 exchange，检查代码后缀是否与 exchange 一致，并找出重复代码和没有返回的代码。"
date: "2026-12-15"
category: "接口教程"
tags: ["元数据", "标的代码", "数据质量", "Python SDK"]
---

自选列表如果来自多个地方，可能混进后缀写错、重复或者已经查不到的代码。我们的标的元数据每条记录都带 `symbol`、`code` 和 `exchange`，可以用来在取行情之前先把名单检查一遍。按地区和类型给自选分组，见 [按标的类型和地区整理一份自选](/posts/group-symbols-by-type/)。

## 三个字段

`instruments.get` 传入代码列表时返回记录列表。每条记录必有：

- `symbol`：带交易所后缀的标的代码，例如 `600519.SH`；
- `code`：不带后缀的纯代码，例如 `600519`；
- `exchange`：交易所代码，例如 `SH`、`SZ`、`HK`、`US`。

我们的代码格式是 `{代码}.{交易所后缀}`，后缀有 `.SH`、`.SZ`、`.BJ`、`.US`、`.HK`。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
requested = ["600519.SH", "000001.SZ", "00700.HK", "AAPL.US"]
instruments = qd.instruments.get(requested)
~~~

## 检查名单

检查分四步：

1. 请求列表里重复出现的代码，记进 `duplicates`，只保留第一次。
2. 请求了但返回里没有的代码，记进 `missing`。
3. 返回记录的 `symbol` 按最后一个点拆成纯代码和后缀，后缀与 `exchange` 不一致时，记进 `suffix_mismatch`。
4. `code` 与 `symbol` 里的纯代码不一致时，同样记进 `suffix_mismatch`。

下面的记录是构造的，用来看各类问题，不是接口返回。

~~~python
def check_symbols(instruments: list[dict], requested: list[str]) -> dict:
    """核对代码后缀与 exchange，并找出重复和缺失的代码。"""
    duplicates = []
    seen = set()
    unique = []
    for symbol in requested:
        if symbol in seen:
            duplicates.append(symbol)
        else:
            seen.add(symbol)
            unique.append(symbol)

    by_symbol = {item["symbol"]: item for item in instruments if item.get("symbol")}
    missing = [symbol for symbol in unique if symbol not in by_symbol]
    suffix_mismatch = []
    ok = []
    for symbol in unique:
        item = by_symbol.get(symbol)
        if item is None:
            continue
        code_part, _, suffix = symbol.rpartition(".")
        exchange = item.get("exchange")
        code = item.get("code")
        problems = []
        if not suffix or exchange is None or suffix.upper() != str(exchange).upper():
            problems.append("suffix_exchange")
        if code is not None and code_part != code:
            problems.append("code")
        if problems:
            suffix_mismatch.append({"symbol": symbol, "exchange": exchange, "code": code, "problems": problems})
        else:
            ok.append(symbol)
    return {
        "ok": ok,
        "duplicates": duplicates,
        "missing": missing,
        "suffix_mismatch": suffix_mismatch,
    }


sample_instruments = [
    {"symbol": "600519.SH", "code": "600519", "exchange": "SH"},
    {"symbol": "000001.SH", "code": "000001", "exchange": "SZ"},
    {"symbol": "00700.HK", "code": "00700", "exchange": "HK"},
]
sample_requested = ["600519.SH", "000001.SH", "00700.HK", "00700.HK", "AAPL.US"]
print(check_symbols(sample_instruments, sample_requested))
~~~

构造示例里，`600519.SH` 和 `00700.HK` 一致，放进 `ok`。`000001.SH` 的后缀是 `SH`，记录里的 `exchange` 是 `SZ`，放进 `suffix_mismatch`。`00700.HK` 请求了两次，第二次记进 `duplicates`。`AAPL.US` 没有返回，放进 `missing`。

后缀不一致的代码不要自动改写后再去请求，先人工确认原本想要哪只标的。没有返回的代码也不要当成已经退市，先检查后缀和前导 0 是否写对。

## 问答

**问：港股代码 700.HK 和 00700.HK 会被当成同一只吗？**

答：本文按字符串完全相同来比较。港股代码是 5 位数字，写成 `00700.HK`。少写前导 0 的代码可能查不到，会落进 `missing`。

**问：exchange 和 region 是一回事吗？**

答：不是。`exchange` 是交易所代码，`region` 是市场地区，取值 `CN`、`US`、`HK`。沪、深、北的 `region` 都是 `CN`，但 `exchange` 不同。

> 字段见 [获取标的元数据](https://docs.quantdash.net/zh-hans/api-reference/%E5%9F%BA%E7%A1%80%E4%BF%A1%E6%81%AF/%E8%8E%B7%E5%8F%96%E6%A0%87%E7%9A%84%E5%85%83%E6%95%B0%E6%8D%AE.md)。代码格式见 [REST API 说明](https://docs.quantdash.net/zh-Hans/api-reference/introduction)。示例记录不是行情。
