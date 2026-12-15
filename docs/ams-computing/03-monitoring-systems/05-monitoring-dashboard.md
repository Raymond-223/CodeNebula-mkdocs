---
title: Monitoring Dashboard & Visualization
---

# Monitoring Dashboard & Visualization

## Introduction

界面每秒收到一万条数据，但屏幕每秒只刷新几十次。若为每条数据都重绘，事件队列会让界面逐渐落后。Dashboard 的职责是让人及时理解状态，不能把显示速度误当成采集速度。

## Install Qt in the Intended Interpreter

先按Python篇建立虚拟环境，再执行`python -m pip install PyQt6==6.7.1 PyQt6-Qt6==6.7.3`，用`python -c "from PyQt6.QtCore import QT_VERSION_STR; print(QT_VERSION_STR)"`确认导入。正常运行需要图形桌面及系统图形库；本版CI用QT_QPA_PLATFORM=offscreen检查生命周期，不能代替实际桌面可用性。

`@pyqtSlot(int)`是装饰器：Python在定义函数后用该标记登记Qt槽的参数类型和元对象信息，不会创建新线程。跨线程Queued Connection把每次调用和参数排到接收线程的事件队列；大量逐样本信号可以占用内存并导致旧事件回放，所以三条记录的教学例子不能直接扩成万条/秒。

## Event Loop & Thread Affinity

Qt Event Loop 从事件队列取出输入、绘制、计时和跨线程消息并分派处理。事件处理函数长时间不返回，就会阻塞后续事件。Qt 的 GUI 对象在主线程使用；后台 Worker 负责网络和计算，通过 Signal & Slot 传递结果。在合适的跨线程自动或队列连接中，Slot 在接收对象所属线程的事件循环执行；直接连接会在发射方线程执行，不能盲目依赖名字判断线程。

`QThread` 对象本身通常属于创建它的线程，不等于线程内的 Worker。常见设计是将 Worker QObject 移到 QThread，在该线程创建和使用其计时器、Socket 等对象，再通过信号传递不可变数据。接收方没有运行事件循环时，排队信号也不会自动得到处理。下面从同线程信号槽开始，再将对象移到后台，最后接回完整界面。三个程序分别运行，避免混用已有QApplication实例。

## Step 1: QObject, Signal & Slot

QObject定义信号和槽的身份；连接后发出信号会将参数交给槽。同线程默认连接可直接调用，因此这个最小例子先不启动线程，也不需要事件循环来排队。

```python
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot
class Sender(QObject):
    sample = pyqtSignal(int)
class Receiver(QObject):
    def __init__(self):
        super().__init__(); self.received = []
    @pyqtSlot(int)
    def accept(self, value):
        self.received.append(value)
sender, receiver = Sender(), Receiver()
sender.sample.connect(receiver.accept)
sender.sample.emit(7)
assert receiver.received == [7]
print(receiver.received)
```

先connect建立关系，再emit提供参数。信号并不是共享变量，也不是自动创建线程；此时槽在发送线程中立即执行。跨线程时再引入事件循环和归属。

## Step 2: Move the Producer to a Worker Thread

第二步只使用QCoreApplication，不引入窗口和绘图。StageWorker移入后台后，线程启动信号调用produce；接收器保留主线程归属，跨线程信号把序号交给主循环。

```python
from PyQt6.QtCore import QObject, QThread, QCoreApplication, pyqtSignal, pyqtSlot
class StageWorker(QObject):
    sample = pyqtSignal(int)
    finished = pyqtSignal()
    @pyqtSlot()
    def produce(self):
        assert QThread.currentThread() == self.thread()
        for seq in (7, 8, 9): self.sample.emit(seq)
        self.finished.emit()
class Receiver(QObject):
    def __init__(self):
        super().__init__(); self.values = []
    @pyqtSlot(int)
    def accept(self, value):
        assert QThread.currentThread() == app.thread()
        self.values.append(value)
app = QCoreApplication([])
thread, worker, receiver = QThread(), StageWorker(), Receiver()
worker.moveToThread(thread)
thread.started.connect(worker.produce)
worker.sample.connect(receiver.accept)
worker.finished.connect(worker.deleteLater)
worker.finished.connect(thread.quit)
thread.finished.connect(app.quit)
thread.start(); app.exec()
assert thread.wait(2000) and receiver.values == [7, 8, 9]
print(receiver.values)
```

这个producer只执行三个很短的发送，没有无限循环或阻塞I/O；不能据此推断长任务能响应取消。worker结束时先安排销毁和线程退出，应用等线程finished再退出，事件队列因而有机会处理已发出的序号。第三步才加入周期生产、关闭请求和绘图。

## Step 3: Add Painting & Coordinated Exit

QObject 是 Qt 对象模型的基础，提供线程归属、父子对象关系和信号槽等机制；它不是 Python 任意对象的另一个名字。Signal 发送事件通知，Slot 是接收处理函数，Queued Connection 将调用排进接收者线程的事件循环。第3步沿用前述线程交互。QPointF表示浮点像素坐标；QPolygonF保存按顺序连线的点集合；QPainter在绘制回调paintEvent中操作当前控件，不能由后台线程持有并直接画界面。update只是请求稍后重绘，不会同步调用paintEvent。以下完整 PyQt6 6.7 示例让 Worker 的计时器在后台生成三次同一设备模式的快照，界面槽只在主线程更新，最后协调退出。

```python
import sys
from PyQt6.QtCore import QObject, QThread, QTimer, QPointF, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QApplication, QLabel
from PyQt6.QtGui import QPainter, QPolygonF
class Worker(QObject):
    sample = pyqtSignal(dict)
    finished = pyqtSignal()
    @pyqtSlot()
    def start(self):
        self.count = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(30)
    @pyqtSlot()
    def tick(self):
        assert QThread.currentThread() == self.thread()
        if self.thread().isInterruptionRequested():
            self.timer.stop(); self.finished.emit(); return
        self.count += 1
        self.sample.emit({"device_id": "A", "session_id": "s1", "seq": self.count + 6,
                          "time_ms": 1735689600000 + self.count * 30, "quality": 1,
                          "value": 21.5 + (self.count - 1) * 0.1})
        if self.count == 3:
            self.timer.stop(); self.finished.emit()
class View(QLabel):
    def __init__(self, thread):
        super().__init__("Waiting")
        self.worker_thread = thread
        self.values = []
        self.temperatures = []
        self.resize(360, 140)
    @pyqtSlot(dict)
    def receive(self, value):
        assert QThread.currentThread() == QApplication.instance().thread()
        self.values.append(value["seq"])
        self.temperatures.append(value["value"])
        self.temperatures = self.temperatures[-20:]
        self.setText(f'{value["device_id"]}/{value["session_id"]} seq={value["seq"]} T={value["value"]:.1f} C')
        self.update()
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        points = [QPointF(10 + i * 15, 115 - (t - 21.0) * 25)
                  for i, t in enumerate(self.temperatures)]
        if len(points) > 1:
            painter.drawPolyline(QPolygonF(points))
    def closeEvent(self, event):
        if self.worker_thread.isRunning():
            self.worker_thread.requestInterruption()
            event.ignore()  # 后台完成前不关闭窗口。
        else:
            event.accept()
app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
thread = QThread()
worker = Worker()
worker.moveToThread(thread)
view = View(thread)
thread.started.connect(worker.start)
worker.sample.connect(view.receive)
worker.finished.connect(worker.deleteLater)
worker.finished.connect(thread.quit)
thread.finished.connect(app.quit)
view.show(); thread.start()
app.exec()
assert thread.wait(2000)
print(view.values)
```

按创建、移动、启动、通知、停止来读这个例子。Worker 创建时尚无计时器，先移动到后台线程；`start` 作为后台槽执行后才创建 QTimer，避免计时器属于错误线程。每次 `tick` 发出一个新建的遥测字典，其各字段均为独立标量值，不含被后台修改的共享数组。界面同时保留最多20个温度点，在paintEvent中绘制教学短趋势；示例固定坐标刻度，真实图表需标轴、单位、缺测和动态范围。View 的 `receive` 被排进主线程，断言验证槽执行位置，而不是只凭“用了 Signal”推断线程安全。

正常运行输出 `[7,8,9]`。Worker 先停计时器，发送结束信号，再安排延迟删除及线程退出；主循环一直运行到线程完成，最后 `wait` 确认收尾。如果用户提前关闭窗口，请求中断后仍等待下一次后台事件检查，结果可以是较短列表。中断请求不会强行杀线程；若 Worker 在无限阻塞读取中，就不会检查该标志，因此真实网络输入必须提供超时或取消方式。

这个例子故意不把数据采集塞进 GUI，也没有开发 P2 全系统。它只建立可独立检查的线程归属和退出路径。历史查询使用前置 [Data Storage & SQL Basics](../01-foundations/05-data-storage-sql.md)，数据库连接由存储线程自己创建和关闭，不能随快照传给界面线程。

Qt 官方线程生命周期参考：[QThread](https://doc.qt.io/qt-6/qthread.html)。

## Snapshot, History & Alarm Views

最新状态视图显示数值、单位、质量、数据年龄和在线状态。历史视图显示区间与采样口径，实时窗口与历史查询分开，避免慢查询卡住刷新。告警视图显示设备、规则、触发时刻、当前状态、确认人与恢复时刻；颜色还要配文字和图标，保证可访问性。

后台按业务频率维护状态，GUI 每 200 ms 拉取一次不可变快照，历史用有上限的环形缓冲。即使用户暂停绘图，后台采集和告警仍应推进。快照包含版本或序号，异步历史查询返回后还要检查是否属于当前选择的设备，防止旧请求结果覆盖新视图。

## Pull One Latest Snapshot Instead of Queuing Every Sample

Snapshot（快照）是某一提交版本的完整一致状态。下面后台产生10000条记录，每次覆盖锁保护的单槽；GUI每200ms读取一个独立字典，没有每条记录一个排队信号。历史和告警仍必须走各自完整处理路径，这里的覆盖只用于显示。

```python
import sys, time
from threading import Thread, Lock, Event
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QLabel
lock, done, stop = Lock(), Event(), Event()
latest, produced, overwritten, draws = None, 0, 0, []
def produce():
    global latest, produced, overwritten
    for seq in range(10000):
        if stop.is_set(): break
        record = {"device_id":"A","session_id":"s1","seq":seq,
                  "time_ms":1735689600000+seq,"value":21.5,"quality":1}
        with lock:
            overwritten += int(latest is not None)
            latest = record; produced += 1
        if seq % 100 == 0: time.sleep(.001)
    done.set()
app = QApplication(sys.argv)
label = QLabel("Waiting"); label.show()
def refresh():
    global latest
    with lock:
        record, latest = latest, None
        finished = done.is_set()
    if record is not None:
        draws.append(record["seq"]); label.setText(str(record["seq"]))
    if finished: app.quit()
timer = QTimer(); timer.timeout.connect(refresh); timer.start(200)
worker = Thread(target=produce); worker.start()
try: app.exec()
finally: stop.set(); worker.join(2)
assert not worker.is_alive()
assert produced == 10000 and draws[-1] == 9999
assert overwritten + len(draws) == produced
print({"produced":produced,"draws":draws,"overwritten":overwritten,"slots":1})
```

计数满足产生数=被显示数+被覆盖数，单槽内存与输入条数无关。finished与取走快照在同一锁区观察：若后台在解锁后才写最后一条并结束，本次仍不退出，下一次定时读取才能带走最后快照。否则可能先读倒数第二条，再看见done而过早退出。

慢GUI测试在主线程故意暂停500ms，恢复后仍直接显示最新9999；另外用事件屏障使后台恰在一次GUI读取后完成，确认下一次仍显示9999。Qt计时器超期会合并超时通知，但不保证准时刷新。关闭窗口后的finally请求停止并等待后台退出；此处只模拟内存输入，真实阻塞网络必须另有唤醒机制。

## Downsampling & Rendering Budget

若视窗宽 $W$ 像素，展示 $N\gg W$ 个样本时，可把样本按横轴像素分桶，保留每桶最小值和最大值，最多绘约 $2W$ 个点。例如 10 万个点、1000 像素，最多约 2000 个极值点。这是展示近似，会丢失桶内形状；均值采样还可能隐藏尖峰，必须明确口径。

绘图耗时 80 ms、刷新周期 200 ms 时，单次绘图占周期 40%；若耗时超过周期，继续排队刷新只会积压。可合并刷新请求、复用已有图元、限制窗口大小并测量绘图时间。Qt 定时器不是硬实时调度器，忙时会延迟，不应由 GUI 计时器驱动精确采样。

## Keep Min-Max Samples in Their Original Order

每桶先找极值的原始索引，再按索引排序输出，不能总按min再max。下面第二桶最大值9出现在最小值1之前，输出必须保留4、5的时间顺序。

```python
def minmax(points, bucket_size):
    output = []
    for start in range(0,len(points),bucket_size):
        indices = list(range(start,min(start+bucket_size,len(points))))
        lo = min(indices,key=lambda i:points[i][1])
        hi = max(indices,key=lambda i:points[i][1])
        output.extend(points[i] for i in sorted({lo,hi}))
    return output
points = list(enumerate([2,0,5,3,9,1,4,2]))
assert minmax(points,4) == [(1,0),(2,5),(4,9),(5,1)]
```

输入先按事件时间排序并处理缺口；缺测不能跨桶用直线掩盖。极值保留只用于显示，统计和告警仍用原始有效样本。

## Engineering Applications & Self-check

状态不明时显示未知，数据陈旧时显示年龄，连接恢复前保持历史但不把旧值标为当前。UI 关闭应发出停止信号、结束读取并等待后台线程退出，不能让窗口关闭触发未完成写入丢失。复用 [并发与实时数据处理](03-concurrency-real-time-processing.md) 的有界交接，复用 [大规模数据处理与可视化](../02-scientific-data/05-large-scale-data-processing.md) 的图形选择。自查：为什么只减少屏幕点数仍无法降低告警计算负载？因为展示和业务处理必须分开计量。

## Sources

- [Qt 线程与对象文档](https://doc.qt.io/qt-6/threads-qobject.html)：线程归属和连接方式。
- [Qt 定时器文档](https://doc.qt.io/qt-6/qtimer.html)：定时器精度与事件循环。
- [PyQt6 文档](https://www.riverbankcomputing.com/static/Docs/PyQt6/)：Python 绑定。

## Learning Connections

[Domain Overview](index.md) · [Previous: Observability & System Reliability](04-observability-reliability.md) · [Next: Data Acquisition Systems](../04-daq-hardware-interface/01-data-acquisition-systems.md)
