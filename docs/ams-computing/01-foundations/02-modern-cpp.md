---
title: Modern C++ for Scientific Software
---

# Modern C++ for Scientific Software

## Introduction

持续读取设备的程序既要避免每条记录的额外分配，又要在异常时可靠关闭文件。C++ 的价值是可以控制数据布局和资源生命周期，并与操作系统及原生库直接集成；代价是程序员必须承担更严格的正确性责任。本章示例采用 C++17 教学基线，不代表 AMS 的实际标准。

## Compilation & Memory

源文件先预处理展开头文件，再编译为目标文件，最后由链接器解析跨文件符号生成可执行文件。头文件声明接口，源文件定义实现；声明存在而定义未参与链接会产生未定义符号，重复的非内联定义可能违反单一定义规则。运行时动态库缺失与编译失败又属于不同阶段，排查前应先判断错误发生在哪一层。

指针保存地址，可以为空；引用为已有对象提供别名，常用于表达调用者必须提供有效对象。裸指针不会延长对象生命；引用也不能普遍延长它。例外是临时对象直接绑定到局部const左值引用或某些右值引用时，可延长到该引用的生命期；引用形参、返回引用和new初始化等场景另有规则，再绑定一个引用不会再次延长。局部变量通常位于栈（Stack），动态分配对象通常位于堆（Heap）；语言标准更准确的分类是自动、静态、线程（thread_local，每个线程一份）和动态存储期，不能把“栈快、堆慢”当成普适性能结论。结构体成员之间可能有对齐填充，`sizeof` 得到的内存大小不能直接充当跨平台网络格式。

返回局部变量的地址会留下悬空指针；`vector` 扩容会使旧元素的指针和引用失效。数据已经释放但地址看似仍然可读，不意味着程序正确。所有权说明谁负责销毁对象，借用说明谁只能临时使用；设计接口时先回答这两件事。

## Construction, Copying & Moving Before Ownership Transfer

构造函数在对象开始生命周期时建立有效状态，析构函数在生命周期结束时清理责任。`Handle a;` 是构造；`Handle b = a;` 会尝试复制构造一个新对象；已经有 b 时再写 `b = a;` 则尝试复制赋值。复制构造和赋值的目标不同，不能把两者都理解为“拷贝几字节”。对于拥有同一句柄的对象，简单复制地址会让两个对象都认为自己应关闭它。

`Handle(const Handle&) = delete;` 在编译期禁止复制构造，`operator=(...) = delete` 禁止复制赋值。这里 `= delete` 是函数声明规则，不是执行释放内存的 `delete` 表达式；编译器会拒绝不允许的操作，避免等到运行时双重释放。一个普通坐标对象可以安全复制坐标值，资源所有者却需要明确的共享、复制资源或转移策略。

移动语义提供第三种选择：将内部资源责任交给另一个对象，使源对象保持有效但受限制的状态。`std::move` 本身只做类型转换，将表达式转成可供移动重载选择的右值引用形式，并不会亲自搬运字节或释放资源；若没有可用移动构造，或const限制了重载匹配，也可能仍然复制。左值通常表示可再次按名字访问的对象，右值常用于临时值；T&&可接收适合转移的右值，但有名字的右值引用变量本身仍是左值表达式。究竟怎样转移由所调用类型决定。对 `unique_ptr`，移动构造转移管理指针，源变空；对一般自定义类型，移动后的值不能一律假定为空。

下面用普通对象演示复制后的独立值，再用单个动态 int 对象的所有者演示转移。对 `unique_ptr` 写 `auto third = owner;` 会被编译器拒绝，不能靠复制语法制造两个独占所有者。

```cpp
#include <iostream>
#include <memory>
#include <utility>
struct Point { int x; };
int main() {
    Point a{7};
    Point b = a;
    b.x = 9;
    auto owner = std::make_unique<int>(42);
    auto receiver = std::move(owner);
    std::cout << a.x << " " << b.x << " " << (owner == nullptr)
              << " " << *receiver << '\n';
}
```

输出 `7 9 1 42`。Point 的复制产生独立的整数成员；所有者移动则改变谁负责销毁同一个动态对象。接下来再读资源清理例子中的禁复制声明和移动操作，就能把语法与资源责任对应起来。

## From Manual Cleanup to RAII

Resource Acquisition Is Initialization（RAII，资源获取即初始化）把取得和释放责任绑定到对象生命周期；下面先比较手工路径与析构清理，再讨论边界。

先把“资源”想成借来的一把钥匙：取得钥匙后，调用方负责归还。文件句柄、网络连接、锁和堆对象都有类似责任。指针只是地址，地址本身不会记录谁该释放、何时释放。若函数在取得资源后有三个返回分支，就必须在每个分支正确释放；将来增加第四个分支时很容易漏掉。异常还会绕过后面的普通语句，因此把释放写在函数末尾也不可靠。

下面用一个模拟句柄计数，而不是故意泄漏真实文件。`open_handle` 表示取得资源，`close_handle` 表示归还，`live` 让未归还的责任可观察。先运行手动版本，再用对象封装同一责任。保存为 `ownership.cpp`，按 C++17 编译执行。

```cpp
#include <iostream>
#include <memory>
#include <utility>
#include <stdexcept>
int live = 0;
void open_handle() { ++live; }
void close_handle() { --live; }
void manual() {
    open_handle();
    throw std::runtime_error("read failed");
    close_handle(); // 异常使这条普通语句无法执行。
}
class Handle {
public:
    Handle() { open_handle(); }
    ~Handle() { close_handle(); }
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
};
void managed() {
    Handle resource;
    throw std::runtime_error("read failed");
}
struct Node { std::weak_ptr<Node> next; };
int main() {
    try { manual(); } catch (const std::exception&) {}
    std::cout << "manual outstanding=" << live << '\n';
    close_handle(); // 仅为演示恢复模拟计数，真实代码不能靠外层猜测清理。
    try { managed(); } catch (const std::exception&) {}
    std::cout << "RAII outstanding=" << live << '\n';
    auto owner = std::make_unique<int>(42);
    auto moved = std::move(owner);
    std::cout << "empty=" << (owner == nullptr) << " value=" << *moved << '\n';
    auto a = std::make_shared<Node>();
    auto b = std::make_shared<Node>();
    a->next = b; b->next = a;
    std::weak_ptr<Node> observer = a;
    if (auto strong = observer.lock()) {
        if (strong.get() != a.get()) return 1;
    }
    a.reset(); b.reset();
    std::cout << "expired=" << observer.expired() << '\n';
}
```

四行输出依次包含 `manual outstanding=1`、`RAII outstanding=0`、`empty=1 value=42` 和 `expired=1`。第一行定位了问题：异常已被捕获，但资源责任仍然悬着。第二行不是因为 `catch` 帮忙关闭，而是栈展开销毁了 `resource`，调用析构函数。若构造函数自身失败，尚未构造完成的对象不会调用自己的析构函数；已经完成构造的成员会清理，所以每一项资源都应尽早交给可靠的成员封装。进程被强制终止时则不能依赖正常析构。

删除复制操作是为了防止两个 Handle 对象都以为自己拥有同一资源，导致重复释放。实际需要转移时，应实现正确移动操作，或直接使用标准资源包装器。`unique_ptr` 就是动态对象的独占所有者；移动后原所有者为空，接收方获得销毁责任，借用的裸指针并没有这种责任转移。

如果多个独立任务确实需要共同延长一个对象的生命，可以使用 `shared_ptr`。每增加一个强所有者，强引用计数增加；最后一个强所有者消失时销毁对象。若 A 强持有 B 且 B 强持有 A，外部引用全部消失后，两个强计数仍非零，构成循环。例子把关系边定义成 `weak_ptr`，它观察对象而不维持存活；通过 `lock()` 临时取得强引用后才能安全使用。若把 `Node::next` 改成 `shared_ptr`，最后的 `expired` 会变为 0，这是关系设计的问题，而非引用计数实现失效。

## Borrowing, Iterators and Safe Observation

`const T&`借用只读对象，避免复制大容器，但const并不证明没有别的别名修改底层对象；借用者必须保证使用期间对象仍存在。Iterator（迭代器）表示容器中的位置，`begin()`指向首元素，`end()`是不能解引用的尾后位置，`++it`推进，`*it`访问元素；下面accumulate使用的就是半开区间[begin,end)。vector扩容可能使这些位置全部失效。

weak_ptr不能直接解引用。实际使用写成`if (auto strong = observer.lock()) { /* 使用strong */ }`：lock成功取得临时shared_ptr，整个使用区间由strong维持生命；失败得到空指针。先expired再裸取对象不是可靠的并发检查。shared_ptr的控制块支持多个不同智能指针实例并发增减计数；同一个shared_ptr变量被并发读写仍需锁或相应原子接口；被管理对象本身也需要自己的同步。

## Stack, Heap & Lifetime Trace

![自动对象、堆对象与所有权交接](../assets/diagrams/lifetime.svg)

`moved` 这个智能指针变量本身具有自动存储期，被管理的 `int` 是动态对象。退出 `main` 时先销毁所有者，再由所有者释放动态对象，不能把两者混成“智能指针都在堆上”。练习：在 `managed` 中先构造两个 Handle，再抛异常，说明析构顺序并预测计数；再说明为什么仅仅返回局部对象地址不能延长它的生命。需要诊断真实释放后使用时，回到工具链篇的 ASan，而不是凭输出碰巧正确来判断。

## RAII & Object Design

前述RAII清理机制适用于标准资源包装，因此 `std::vector`、`std::string` 和文件流比成对手写 `new/delete` 更容易维护。`std::unique_ptr` 表达独占所有权，可移动不可复制；`std::shared_ptr` 用引用计数表达共享所有权，循环引用需要 `weak_ptr` 等设计打断，共享所有权也不意味着对象线程安全。

Invariant（不变量）是每次公开操作完成后都必须保持的条件；容量为200的队列应始终满足0<=size<=200，push在满时必须等待或拒绝，不能破坏该条件。继承表达可替换的接口并允许通过基类指针销毁派生对象时，基类应有公开虚析构函数；若禁止这种销毁，也可设计为受保护非虚析构函数。虚函数实现动态分派；只有数据复用通常更适合组合。不要为了一个简单记录创建复杂继承树。Standard Template Library（STL）的容器提供不同布局：`vector` 连续存储适合顺序分析，`map` 提供有序查找，但节点分配有代价；优先按访问模式选择，再测量性能。

## Worked Example

以下完整程序将样本放入连续数组，使用标准算法计算均值，所有资源自动释放。

```cpp
#include <iostream>
#include <numeric>
#include <vector>
int main() {
    const std::vector<double> samples{2.0, 4.0, 6.0};
    const double sum = std::accumulate(samples.begin(), samples.end(), 0.0);
    std::cout << sum / samples.size() << '\n';
}
```

保存为 `mean.cpp`，使用 `c++ -std=c++17 -Wall -Wextra mean.cpp -o mean` 编译；输出 `4`。初值 `0.0` 决定累加类型，误写为 `0` 会使浮点样本的累加发生整数截断。生产接口还应定义空输入的行为，不能直接除以零。

## Dynamic Dispatch Through a Base Interface

虚函数允许经基类接口调用时，按实际对象类型选择实现。override要求编译器检查派生声明确实覆盖基类虚函数；如果通过基类指针删除派生对象，基类需要虚析构函数，才能正确执行整条派生到基类的销毁链。下面程序用独占所有者保存派生对象，但调用者只使用基类接口。

```cpp
#include <iostream>
#include <memory>
struct Source {
    virtual double read() const = 0;
    virtual ~Source() = default;
};
struct Simulator final : Source {
    double read() const override { return 21.5; }
    ~Simulator() override { std::cout << "Simulator closed\n"; }
};
int main() {
    std::unique_ptr<Source> source = std::make_unique<Simulator>();
    std::cout << source->read() << '\n';
}
```

输出21.5和Simulator closed。`read()=0`使Source成为抽象接口，不能直接实例化；final表示本例不再允许从Simulator派生。这里演示动态分派与销毁，不承诺虚函数一定产生可测性能瓶颈。把派生对象按值赋给基类可能发生对象切片，接口多态应使用适当的引用或指针。

## Exceptions & Boundaries

异常代表当前操作无法满足契约。通常按 `const std::exception&` 捕获并在最外层转换为明确退出码；中间层如果不能恢复，就让异常传播。析构函数一般不能向外抛异常。接口可以用值返回独立结果，用 `const` 引用借用只读大对象，用所有权类型表达转移；不要让调用方猜测返回的裸指针该不该释放。

Python 适合快速组织分析流程，C++ 适合原生库集成、明确延迟和计算热点；C++ 不保证比使用 NumPy 的 Python 快，因为 NumPy 已将大量计算交给原生实现。先用分析器定位热点，再考虑通过绑定连接两种语言；跨边界时要规定数组类型、内存连续性、错误转换和生命周期，详见 [面向科学计算的 Python](03-python-scientific-computing.md)。

## Limitations & Self-check

RAII 不能解决所有悬空引用，智能指针不能解决所有并发问题。尝试解释为什么 `vector` 扩容后缓存的元素地址可能失效；再用 [工程工具链](04-engineering-toolchain.md) 的内存检查方法验证。将数据编码为字节时返回 [科学数据格式与数据模型](../02-scientific-data/01-scientific-data-models.md)，不要直接发送对象内存。

## Sources

- [C++ 核心指南](https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines)：所有权、RAII 与接口原则。
- [cppreference：对象生命周期](https://en.cppreference.com/w/cpp/language/lifetime)：存储与生命周期，权威社区参考而非标准原文。
- [ISO C++ 工作组公开资料](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/)：标准工作组公开资料。

## Learning Connections

[Domain Overview](index.md) · [Previous: Linux & Development Environment](01-linux-development-environment.md) · [Next: Python for Scientific Computing](03-python-scientific-computing.md)
