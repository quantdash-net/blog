---
title: "行情库每天更新，怎样让上周的报告还能原样复算？"
description: "给报告保留独立的 SQLite 输入批次，用两个滚动五日窗口验证旧数据回读、重复批次保护和写入失败时的事务回滚。"
date: "2027-01-02"
category: "接口教程"
tags: ["SQLite", "数据管理", "研究复现", "Python SDK"]
---

周五做了一份最近五日收盘均值报告。周一又跑了一次，数据库里多了一根日线。现在打开上周的报告，再执行一次“取最近五根”，周五用的第一条记录已经被挤出窗口。即使行情从来没有修订过，也能出现这种差异。

如果表里只存最新值，[按标的、时间戳和复权口径更新日线](/posts/sqlite-daily-bars/)就够用。报告还需要回答另一个问题：当时到底读了哪五条记录？

## 给输入存一份带编号的副本

下面每个批次只存一只标的的五个日线收盘价。批次表登记标的、周期和复权口径，明细表用批次号和行情时间戳作联合主键。两张表在同一事务里写入，批次号重复时拒绝覆盖。

使用 Python 3.11，按顺序运行三段代码。示例只操作内存库，不接触已有文件。每组测试都新建连接，调用写入函数前没有其他待提交事务。

~~~python
import sqlite3
from contextlib import closing
from math import fsum, isfinite
from datetime import datetime
from zoneinfo import ZoneInfo

def setup(db):
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("""CREATE TABLE runs(
        run TEXT PRIMARY KEY NOT NULL, symbol TEXT NOT NULL,
        period TEXT NOT NULL, adjust TEXT NOT NULL)""")
    db.execute("""CREATE TABLE inputs(
        run TEXT NOT NULL REFERENCES runs(run),
        ts INTEGER NOT NULL, price REAL NOT NULL CHECK(price > 0),
        PRIMARY KEY(run, ts))""")

def save(db, run, symbol, adjust, rows):
    if len(rows) != 5 or any(p is None or not isfinite(p) or p <= 0
                             for _, p in rows):
        raise ValueError("需要五条有效收盘价")
    with db:
        db.execute("INSERT INTO runs VALUES (?, ?, '1d', ?)", (run, symbol, adjust))
        db.executemany("INSERT INTO inputs VALUES (?, ?, ?)",
                       [(run, t, p) for t, p in rows])

def read(db, run):
    rows = db.execute("SELECT ts, price FROM inputs WHERE run=? ORDER BY ts",
                      (run,)).fetchall()
    if len(rows) != 5:
        raise ValueError("批次不存在或数据不完整")
    return rows

def average(rows):
    return fsum(p for _, p in rows) / len(rows)
~~~

## 故意让第五条写入失败

用 1 至 5 代替时间戳，价格也用构造值。第一次模拟误用已有编号，第二次让一个新批次的最后一条重复第四条的时间戳。如果回滚生效，表里应该只剩最初的一批、五条明细。

~~~python
demo = [(i, 10 + i) for i in range(1, 6)]
with closing(sqlite3.connect(":memory:")) as db:
    setup(db)
    save(db, "A", "DEMO", "none", demo)
    for key, rows in [("A", demo), ("B", demo[:4] + [demo[3]])]:
        try:
            save(db, key, "DEMO", "none", rows)
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("重复键未被拦截")
    assert db.execute("SELECT count(*) FROM runs").fetchone() == (1,)
    assert db.execute("SELECT count(*) FROM inputs").fetchone() == (5,)
    assert read(db, "A") == demo and average(read(db, "A")) == 13
~~~

## 用两次真实取数回放周五和周一

按 [Python SDK 快速开始](https://docs.quantdash.net/zh-Hans/sdk/python-quickstart) 配置 `QUANTDASH_API_KEY`，需要深市日线权限。实测用 QuantDash SDK 0.1.0，通过[日线接口](https://docs.quantdash.net/zh-hans/api-reference/k线数据/获取k线数据.md)请求 `000001.SZ` 的不复权收盘价。两个窗口分别截至 2026 年 12 月 18 日和 21 日。

~~~python
from quantdash import QuantDash

sh = ZoneInfo("Asia/Shanghai")
symbol, adjust = "000001.SZ", "none"

def window(qd, last):
    stop = int(datetime(2026, 12, last + 1, tzinfo=sh).timestamp() * 1000) - 1
    data = qd.klines.get(symbol, period="1d", count=5, end_time=stop,
                         adjust=adjust)
    rows = sorted(zip(data["timestamp"], data["close"], strict=True))
    days = [datetime.fromtimestamp(t / 1000, sh).date() for t, _ in rows]
    expected = [14, 15, 16, 17, 18] if last == 18 else [15, 16, 17, 18, 21]
    if [str(d) for d in days] != [f"2026-12-{n:02d}" for n in expected]:
        raise ValueError("日期与回放样本不符")
    return rows

with QuantDash() as qd:
    friday = window(qd, 18)
    monday = window(qd, 21)

with closing(sqlite3.connect(":memory:")) as db:
    setup(db)
    save(db, "fri", symbol, adjust, friday)
    original = average(read(db, "fri"))
    save(db, "mon", symbol, adjust, monday)
    old, new = read(db, "fri"), read(db, "mon")
    assert old == friday and new == monday
    assert average(old) == original
    counts = db.execute("SELECT count(*), count(DISTINCT ts) FROM inputs").fetchone()
    print(counts, len(dict(old).keys() & dict(new).keys()))
    print("旧报告复算一致", average(old) == original)
    print("两个窗口均值相同", average(old) == average(new))
~~~

## 为什么 6 个日期要存 10 行

两次请求各返回五条。周五窗口从 12 月 14 日到 18 日，周一窗口从 15 日到 21 日。两个窗口共用 15、16、17、18 日的四条记录。

| 检查 | 实测结果 |
| --- | --- |
| 两批明细合计 | 10 行 |
| 不同的行情时间戳 | 6 个 |
| 写入周一批次后回读周五批次 | 五条时间戳和收盘价逐项相同，均值复算一致 |
| 用周一窗口替代周五窗口 | 均值发生变化 |

四条重叠记录的收盘价在本次实测中也完全相同。差异来自滚动窗口更换了一条输入。两次请求都在写作时执行，周五和周一代表窗口截止日。这个实验没有检测到历史价格修订，也无法还原当时服务器发布过哪些版本。

## 落到自己的报告里

内存连接关闭后数据就会消失。要跨天回读，可在有存储权限的本地目录新建专用 SQLite 文件，首次建库时运行一次建表语句，每次连接都启用外键。为每份报告分配唯一批次号，写入成功后把编号和计算代码版本一起记进报告。重新打开时按原编号读取，不要重新查询最新五根。

示例只复现五日均值的输入。若报告还依赖成交量、基金持仓或筛选名单，也需要保留相应输入。数据量很大时，可以只为正式发出的报告保存副本，日常更新继续写入原有行情表。
