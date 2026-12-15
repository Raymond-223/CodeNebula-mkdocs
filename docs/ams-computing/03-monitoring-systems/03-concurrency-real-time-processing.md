---
title: Concurrency & Real-time Data Processing
---

# Concurrency & Real-time Data Processing

## Introduction

当接收、计算和 GUI 更新都在一个线程中执行，任何一次慢绘图都可能让接收缓冲积压。并发的目标是隔离等待和计算阶段，而不是自动提高速度。这里的监控是有延迟目标的软实时程序，不提供硬实时截止保证。

## Soft Deadlines and Failure Ownership

软实时允许少量迟到但会降低服务质量，例如界面希望500ms内更新；硬实时将错过截止本身视为系统失效，需要可证明的最坏执行、调度和I/O边界。普通桌面Python/Qt示例只属于软实时。

线程内未捕获异常不会自动重新抛到主线程。管理者须通过错误队列或Future取得故障，设置停止事件并唤醒上游，再用有限等待收尾。下面先看正常队列，再运行消费者故障的独立短例，避免把join卡死当成正常等待。

## Processes, Threads & Shared State

Process 有独立虚拟地址空间，Thread 共享所属进程的地址空间但拥有各自执行栈。线程共享数据方便，也使 Race Condition 出现：两个线程各自读旧计数、加一再写回，会丢失一次更新。Mutex 让临界区互斥，Condition Variable 让线程等待“队列非空”等谓词；等待返回后必须重新检查谓词，因为唤醒并不保证条件仍成立。

Atomic 能对单个操作提供规定的原子性和内存顺序，不能自动保持多个字段组成的不变量。Snapshot（快照）是一个提交版本的完整一致状态；例如值、时间戳和质量标志必须作为同一快照更新，不能读到新值配旧时间。C++ 要遵守内存模型，Python 也不能依赖 GIL 将一串业务操作视为原子事务。高耗时计算放进锁内会让其他线程一直等待，因此先在锁外计算，再短暂提交快照。

## Producer–Consumer & Shutdown

![有界队列把接收、处理与界面分开](../assets/diagrams/queue.svg)

生产者负责输入，消费者负责处理，中间用线程安全的有界队列。队列同时提供数据交接和Backpressure（背压，即下游通过容量/等待把处理压力传回上游）：满时生产者阻塞或执行明确丢弃策略。下面用 sentinel 表示结束，消费者对每个取出项调用 `task_done`，主线程等待数据处理和线程退出。

```python
from queue import Queue
from threading import Thread
q = Queue(maxsize=2)
def consume():
    while True:
        item = q.get()
        try:
            if item is None: return
            print(item * 2)
        finally: q.task_done()
worker = Thread(target=consume); worker.start()
for x in (1, 2, None): q.put(x)
q.join(); worker.join()
```

输出依次为 2、4。此处数据类型不包含 `None`，所以它可以充当停止标记。长期程序还要处理消费者异常：捕获并传递致命故障、停止上游并防止主线程无限 `join`；不要仅设置 daemon 然后依靠进程结束截断写入。网络输入需有限超时或显式关闭来唤醒阻塞读取。

## Pass the Same Device Record Through a Queue

整数例子用来观察队列机制；换成真实结构时，接收方不应把仍会被生产者修改的字典随意共享。这里复制一次记录作为交接快照，消费者检查并产生新状态，结束标记与业务记录类型不同。

```python
from queue import Queue
from threading import Thread
record = {"device_id": "A", "session_id": "s1", "seq": 7, "time_ms": 1735689600000, "value": 21.5, "quality": 1}
queue, states = Queue(maxsize=2), []
def process():
    while True:
        item = queue.get()
        try:
            if item is None: return
            assert {"device_id", "session_id", "seq", "value"} <= item.keys()
            states.append((item["device_id"], item["session_id"], item["seq"], item["value"]))
        finally:
            queue.task_done()
thread = Thread(target=process); thread.start()
queue.put(dict(record)); queue.put(None)
queue.join(); thread.join()
assert states == [("A", "s1", 7, 21.5)]
print(states)
```

这个浅拷贝只适用于当前各字段均为标量的约定。若以后加入共享可变数组，需要独立拷贝、不可变数据或明确所有权协议，不能照搬dict复制就宣称所有数据线程安全。

## Count Completed Queue Tasks Even After a Consumer Failure

Queue每次put把未完成计数加1，get只取出，不减计数；task_done减1，join等待计数归零。sentinel也由put加入，因此仍须task_done。处理失败也要结清已取项，但结清并不表示业务成功，必须另外传播错误。

```python
from queue import Queue, Empty
from threading import Thread, Event
q, errors, stop = Queue(4), Queue(), Event()
for value in (1,"bad",3): q.put(value)
def consume():
    while not stop.is_set():
        try: item = q.get(timeout=.1)
        except Empty: return
        try:
            if type(item) is not int: raise ValueError("invalid work item")
        except Exception as exc:
            errors.put(exc); stop.set()
        finally: q.task_done()
thread = Thread(target=consume); thread.start(); thread.join(2)
assert not thread.is_alive() and stop.is_set()
cancelled = 0
while True:
    try: q.get_nowait()
    except Empty: break
    cancelled += 1; q.task_done()
q.join()
assert type(errors.get_nowait()) is ValueError and cancelled == 1
print("consumer failure propagated; cancelled:", cancelled)
```

这里有限输入在启动前已入队，没有仍在阻塞put的生产者。长期系统需先停止生产，put采用超时并检查stop，待消费者退出后才排空及计数取消项。不能在仍有生产者时认为一次empty检查就完成收尾。

## Watch a Queue Fill Before Choosing a Policy

假设每一步输入两条、消费一条，容量为 3。初始 0；第一步输入后 2，消费后 1；第二步输入后 3，消费后 2；第三步先加入一条变为 3，第二条就不能进入。满队列不是偶发异常，而是持续速度差的必然结果。阻塞策略使生产者等待空位，再把压力传到上游；丢新策略保持已排队历史，丢旧策略优先新鲜度，但两者都必须报告丢弃数。

![队列增长、满队列与三种处理选择](../assets/diagrams/backpressure.svg)

若接收线程被阻塞，TCP 接收缓冲也可能逐渐填满，使发送端阻塞；设备端能否暂停则由设备契约决定。若它不能暂停，压力最终会变成设备缓冲溢出，不能只凭用户队列没有丢数据就宣称端到端无损。队列策略必须与“历史要完整”还是“界面要最新”一起决定，而不是只看内存能分配多大。

当恢复正常服务率后，积压也不会瞬间消失。输入 100 条/s、消费者恢复到 150 条/s、积压 200 条，忽略波动约需 $200/(150-100)=4$ s 排空。在这四秒内画面仍可能落后，因此监控数据年龄比只看当前接收率更有诊断价值。

## Capacity & Scheduling

令平均生产率为 $\lambda$、服务率为 $\mu$，单位都是条/s。当 $\lambda>\mu$ 持续成立时，有限队列最终会满。若差值固定、初始为空，容量 $B$ 的填满时间近似 $B/(\lambda-\mu)$；例如 120 条/s 输入、100 条/s 处理、容量 200，约 10 s 填满。这是忽略突发和调度的流体近似，不是严格延迟保证。

稳定系统满足适当长期平均条件时，Little's Law 为 $L=\lambda W$，其中 $L$ 是系统平均驻留数量、$W$ 是平均逗留时间。例如每秒 100 条、平均停留 0.2 s，平均有 20 条驻留。平均值不能替代峰值容量和尾延迟预算。

数据存档通常优先完整性，可采用回压或有界磁盘缓冲；界面快照通常优先新鲜度，可覆盖旧快照并计数。告警路径应处理所有需要判断的有效数据，不能仅检查界面降采样后的点。调度器也不能在普通桌面系统上保证准时运行；应测量实际延迟与积压年龄。

## Deadlock & Engineering Applications

Deadlock 可能来自循环持锁等待：A 持状态锁等队列空位，B 需要状态锁才能消费。固定多锁获取顺序、不在锁内进行阻塞 I/O、限制等待并设计取消路径，能降低风险。不要先用 `empty()` 再 `get()`，因为两次调用间其他线程可能改变队列；直接使用带超时的操作并处理空异常。

GUI 线程只接收不可变快照或受控拷贝，后台线程不直接改控件，见 [监控界面与可视化](05-monitoring-dashboard.md)。故障可见性见 [可观测性与系统可靠性](04-observability-reliability.md)。自查：为什么加大队列可能让数据更“旧”？如果消费者崩溃，谁负责停止生产者？

## Sources

- [Python 同步队列文档](https://docs.python.org/3.12/library/queue.html)：容量、任务计数和锁语义。
- [Python 线程文档](https://docs.python.org/3.12/library/threading.html)：锁、条件变量与退出。
- [MIT 排队论讲义](https://web.mit.edu/urban_or_book/www/book/chapter4/4.1.html)：Little's Law 的稳定平均关系。

## Learning Connections

[Domain Overview](index.md) · [Previous: Networking & Communication](02-networking-communication.md) · [Next: Observability & System Reliability](04-observability-reliability.md)
