---
title: Data Storage & SQL Basics
---
# Data Storage & SQL Basics

## From a Log File to a Queryable History

监控界面显示当前值很容易，回答“设备 A 昨天 12:00 到 12:10 的全部有效读数”则需要稳定的历史组织。把每条数据追加到 CSV 可以归档，但每次查询都全文件扫描、重复记录无法自动约束、多个写入步骤失败后难以恢复一致状态。数据库把模式、约束、查询和事务交给统一引擎。本章只学习 P2 所需的关系型存储，不展开完整数据库课程。

关系型数据库把数据组织成表（Table），行是记录（Record），列是字段（Field）。每列规定语义与类型，每行按主键识别。表之间可以通过键关联，而不是把一切复制到一个大文本字段。SQLite 是嵌入应用进程的数据库引擎，通常用一个文件保存数据库，不要求单独启动数据库服务器；它与 CSV 的区别并不是文件扩展名，而是背后的查询、约束和事务机制。

## Design the Measurement Table

先列查询，再定结构。我们需要按设备查一段时间，也需要避免重连重传导致重复保存。采用 `(device_id, session_id, seq)` 作为联合主键：设备标识区分来源，会话区分重启，序号区分本次会话中的记录。时间戳不能单独作为主键，因为两条有效记录可能具有相同毫秒时间。

数值保存为 REAL，时间保存为 INTEGER 毫秒，质量保存为整数。单位和模式版本固定在配置及清单中，不能同一列混放 Celsius 和 Kelvin。Primary Key（主键）是唯一性契约；Index（索引）是加快访问的数据结构，它们的职责不同。主键通常会得到索引支持，但不是给任意列建索引都能提高所有查询速度。

## A Complete SQLite Walkthrough

Python 标准库提供 `sqlite3`。先用 `python -c "import sqlite3; print(sqlite3.sqlite_version)"` 确认解释器包含模块；SQLite 命令行客户端不是本例必要依赖。以下程序使用内存数据库以便重复运行；改为受控文件路径即可持久保存。连接上下文负责事务提交或回滚，不负责关闭连接，所以外层显式使用 `closing`。

```python
import sqlite3
from contextlib import closing
with closing(sqlite3.connect(":memory:")) as db:
    with db:
        db.execute("""CREATE TABLE readings (
            device_id TEXT NOT NULL, session_id TEXT NOT NULL,
            seq INTEGER NOT NULL CHECK(seq BETWEEN 0 AND 4294967295), time_ms INTEGER NOT NULL CHECK(time_ms>=0),
            value REAL NOT NULL CHECK(value BETWEEN -273.15 AND 1000), quality INTEGER NOT NULL CHECK(quality IN (0,1)),
            PRIMARY KEY(device_id, session_id, seq)) STRICT""")
        db.execute("CREATE INDEX by_device_time ON readings(device_id, time_ms)")
        db.executemany("INSERT INTO readings VALUES (?, ?, ?, ?, ?, ?)", [
            ("A", "s1", 1, 1000, 20.0, 1),
            ("A", "s1", 2, 2000, 21.5, 1),
            ("B", "s1", 1, 2000, 30.0, 1),
            ("B", "s2", 1, 3000, 31.0, 1)])
        db.execute("UPDATE readings SET quality=? WHERE device_id=? AND session_id=? AND seq=?",
                   (0, "B", "s1", 1))
        assert db.execute("SELECT session_id, quality FROM readings WHERE device_id=? ORDER BY session_id",
                          ("B",)).fetchall() == [("s1", 0), ("s2", 1)]
    rows = db.execute("""SELECT seq, value FROM readings
        WHERE device_id=? AND time_ms>=? AND time_ms<? AND quality=1
        ORDER BY time_ms, session_id, seq""", ("A", 1000, 2000)).fetchall()
    assert rows == [(1, 20.0)]
    try:
        with db:
            db.execute("INSERT INTO readings VALUES (?, ?, ?, ?, ?, ?)",
                       ("A", "s1", 3, 3000, 22.0, 1))
            db.execute("INSERT INTO readings VALUES (?, ?, ?, ?, ?, ?)",
                       ("A", "s1", 1, 1000, 99.0, 1))
    except sqlite3.IntegrityError:
        pass
    assert db.execute("SELECT count(*) FROM readings").fetchone()[0] == 4
    print(rows)
```

创建表规定了列与非空约束；INSERT 将参数绑定到占位符，不把外部值拼成 SQL；UPDATE 使用完整联合主键，只将 B/s1/1 的质量改为无效；B/s2/1 保持有效；SELECT 按 A、有效质量和 `[1000,2000)` 取记录。第二条 A 数据恰在右边界，因此不出现。ORDER BY 是明确排序要求，不应依赖数据库恰好按插入顺序返回。

最后尝试一个包含两次写入的 Transaction（事务）：先插入新记录，再重复主键。第二次失败会使上下文回滚整个事务，所以新插入的 seq=3 也没有留下，总数仍为 4。事务把多个步骤组成一个成功或失败的逻辑单元；不能把“异常被捕获”误认为事务已经提交。

## SQLite Storage Classes Are Not Column Promises

SQLite 普通表采用动态类型：每个值有 Storage Class（存储类别），包括 NULL、INTEGER、REAL、TEXT、BLOB；列声明带来 Type Affinity（类型亲和性），指导引擎尝试转换，而不是拒绝所有不同类型。普通 `REAL NOT NULL` 可以把无法转换的字符串 `bad` 作为 TEXT 保存，NOT NULL 只拒绝空值。这不是解析器或 Python 驱动偶然失误，而是SQLite的类型模型。

STRICT 表从 SQLite 3.37.0 开始支持，约束存储类型，并允许无损的适当转换；它仍不会自动理解温度单位和采样质量。CHECK 约束表达业务范围，应用层再检查数值类型、有限性和单位。三者各自负责一层，不能把“使用STRICT”当成完整质量控制。

```python
import sqlite3
from contextlib import closing
from math import isfinite
with closing(sqlite3.connect(":memory:")) as db:
    db.execute("CREATE TABLE loose(value REAL NOT NULL)")
    db.execute("INSERT INTO loose VALUES (?)", ("bad",))
    assert db.execute("SELECT typeof(value) FROM loose").fetchone()[0] == "text"
    assert sqlite3.sqlite_version_info >= (3, 37, 0), "STRICT requires SQLite 3.37+"
    db.execute("""CREATE TABLE checked(value REAL NOT NULL
               CHECK(value BETWEEN -273.15 AND 1000)) STRICT""")
    for invalid in ("bad", -300, None):
        try:
            db.execute("INSERT INTO checked VALUES (?)", (invalid,))
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("invalid value accepted")
    def insert(value):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
            raise ValueError("finite numeric input required")
        db.execute("INSERT INTO checked VALUES (?)", (value,))
    insert(21.5)
    assert db.execute("SELECT value FROM checked").fetchall() == [(21.5,)]
```

先向普通表写入字符串，并用 `typeof` 观察真实存储类别，才能理解亲和性；再分别验证严格类型、业务范围和非空约束。CHECK 对 NULL 的逻辑结果有特殊处理，因此不能省略 NOT NULL。应用层的有限性检查也不可省略，因为NaN和无穷大不是有效测量，即使某种数据库转换没有报错。

## Read SQL as a Sequence of Decisions

SELECT 指定返回哪些列；WHERE 指定哪些行合格；ORDER BY 指定输出顺序。以 A 的时间查询为例，先按 `device_id='A'` 找候选，再保留 `1000<=time_ms<2000`、`quality=1`，最后只返回序号和数值。SELECT 本身不改数据，INSERT 增加记录，UPDATE 则修改所有满足 WHERE 的行，不会自动把条件补齐为主键。

联合索引 `(device_id,time_ms)` 可理解为先按设备、再按时间排序的目录：先定位 A 的区间，再定位A中起始时间，沿目录扫描到结束时间即可停止。没有索引时可能检查整张表。这个解释说明为什么谓词组合影响查找，但具体是否用索引仍由优化器决定；小表可能选择扫描。`EXPLAIN QUERY PLAN SELECT ...` 能观察实际计划，不应把输出字符串固定当作跨版本断言。

参考：[SQLite类型](https://www.sqlite.org/datatype3.html)、[STRICT表](https://www.sqlite.org/stricttables.html)。

## Commit, Roll Back, Close and Reopen

前面的with db先尝试seq=3，再遇重复键；异常离开上下文触发rollback，两个写入一起撤回。成功离开则commit。关闭连接不是提交未完成事务的替代品。下面使用临时文件，确认连接关闭后仍能读取已提交行，并实际查看索引计划。

```python
import sqlite3, tempfile
from pathlib import Path
from contextlib import closing
with tempfile.TemporaryDirectory() as task_dir:
    path = Path(task_dir) / "history.sqlite"
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.execute("CREATE TABLE readings(device_id TEXT NOT NULL,time_ms INTEGER NOT NULL,value REAL NOT NULL) STRICT")
            db.execute("CREATE INDEX by_device_time ON readings(device_id,time_ms)")
            db.executemany("INSERT INTO readings VALUES(?,?,?)", [("A",i,float(i)) for i in range(1000)])
        plan = db.execute("EXPLAIN QUERY PLAN SELECT value FROM readings WHERE device_id=? AND time_ms>=? AND time_ms<?",
                          ("A",10,12)).fetchall()
        assert any("by_device_time" in row[3] for row in plan)
        print(plan)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM readings").fetchone() == (1000,)
```

计划中的SEARCH和by_device_time表明本次范围查找使用了索引；数字节点编号和完整文字依SQLite版本变化。Write-ahead Logging（WAL，预写日志）把事务变更先写到日志再按检查点合入主文件，支持读写并发但不允许无限多写者同时提交。WAL不是备份；提交能否承受断电还取决于synchronous、文件系统和设备，见[DAQ持久化](../04-daq-hardware-interface/01-data-acquisition-systems.md#what-persisted-means)。

## Indexes, Concurrency & Boundaries

索引类似按设备及时间排序的查找目录。`(device_id,time_ms)` 适合先筛设备再取时间范围；它不意味着只按时间查询也一定高效。使用 EXPLAIN QUERY PLAN 查看实际策略，再按数据量验证，不根据索引名字猜性能。索引占空间并增加写入维护成本，因此先为高频查询建立少量必要索引。

P2 建议由专门写入线程拥有连接，处理线程通过有界队列交给它；不要把同一连接任意跨线程共享。批量事务减少每条记录单独提交的成本，但批次越大，尚未提交的窗口越大。SQLite 可支持多个读取者，但写入存在串行化和锁竞争，WAL 也不等于多写者同时提交。遇到 busy 错误需要有限等待和显式错误报告，而非无限循环重试。

关闭连接不等于完成备份。在线数据库尤其启用 WAL 时，不应随意只复制主文件当作可靠备份，优先使用 SQLite 备份接口并演练恢复。历史表返回的数据接到监控界面时，还要保持缺口和质量标志；数据库成功返回并不证明设备始终在线。

## Store the Monitoring Record Without Changing Its Identity

```python
import sqlite3
from contextlib import closing
record = {"device_id": "A", "session_id": "s1", "seq": 7,
          "time_ms": 1735689600000, "value": 21.5, "quality": 1}
with closing(sqlite3.connect(":memory:")) as db:
    db.execute("""CREATE TABLE history(
        device_id TEXT NOT NULL, session_id TEXT NOT NULL,
        seq INTEGER NOT NULL CHECK(seq BETWEEN 0 AND 4294967295),
        time_ms INTEGER NOT NULL CHECK(time_ms >= 0),
        value REAL NOT NULL CHECK(value BETWEEN -273.15 AND 1000),
        quality INTEGER NOT NULL CHECK(quality IN (0,1)),
        received_ms INTEGER NOT NULL,
        PRIMARY KEY(device_id,session_id,seq)) STRICT""")
    with db:
        db.execute("INSERT INTO history VALUES (:device_id,:session_id,:seq,:time_ms,:value,:quality,:received_ms)",
                   {**record, "received_ms": 1735689600010})
    assert db.execute("SELECT seq,value FROM history").fetchall() == [(7, 21.5)]
    for key in ("device_id", "session_id", "seq"):
        try:
            with db:
                db.execute("INSERT INTO history VALUES (:device_id,:session_id,:seq,:time_ms,:value,:quality,:received_ms)",
                           {**record, key: None, "received_ms": 1735689600010})
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("NULL identity accepted")
```

本例保存[统一六字段模型](../02-scientific-data/01-scientific-data-models.md#one-telemetry-contract)，received_ms是接收端UTC观测，不属于来源身份。session_id在设备重启或序号空间重新开始时更换；网络重连只换connection_id，重发记录仍用原主键去重。同一会话禁止32位序号回绕，回绕前必须切换经握手确认的新数据会话。

SQLite普通rowid表的某些PRIMARY KEY可接受NULL，联合键含NULL甚至可出现多条看似相同记录；不要套用其他数据库的直觉。INTEGER PRIMARY KEY、WITHOUT ROWID及STRICT表有不同规则；STRICT表主键隐含非空，但显式NOT NULL仍清楚表达跨引擎契约。STRICT约束存储类型，CHECK约束值域，应用层检查有限性和输入类型，不能互相替代。

## Connections & Exercise

前置为 Python 的文件、异常和数据模型；随后在 [P2](../projects/p2-real-time-monitoring.md) 实现历史存储模块。练习：向两个会话分别插入 seq=1，解释为什么都合法；再查询 `[1000,3000)`，预测 A 的结果。对真实持久化流程还应测试回滚、重复主键、写入线程失败和备份恢复。

## Sources

- [Python sqlite3](https://docs.python.org/3.12/library/sqlite3.html)：连接、参数绑定和事务上下文。
- [SQLite transactions](https://www.sqlite.org/lang_transaction.html)：事务及写入行为。
- [SQLite query planner](https://www.sqlite.org/queryplanner.html)：索引和查询计划。

## Learning Connections

[Domain Overview](index.md) · [Previous: Engineering Toolchain](04-engineering-toolchain.md) · [Next: Scientific Data Formats & Data Models](../02-scientific-data/01-scientific-data-models.md)
