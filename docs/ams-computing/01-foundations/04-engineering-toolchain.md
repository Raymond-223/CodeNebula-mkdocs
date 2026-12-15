---
title: Engineering Toolchain
---

# Engineering Toolchain

## Introduction

维护科研软件的第一步不是重写，而是在干净环境中重现原行为。工具链将“我改了一行”变成可复查的证据：哪一版源代码、怎样构建、哪项测试证明行为正确、失败在哪个调用栈。以下以 Git、CMake 3.20+、GCC/Clang 和 GDB 的 Linux 工作流为例。

## Version Control & Review

Git 提交是文件快照和父提交关系；分支是可移动引用。先用 `git status` 识别本地修改，再从明确基线创建任务分支，提交应围绕单一可解释行为。Merge 保留分支拓扑，Rebase 将本地提交重新应用到另一基线并改变提交标识；已共享历史不要未经团队协调重写。冲突解决不能只删除标记，要理解两个分支的意图并重新运行相关测试。

Pull Request（PR）把基线到任务分支的差异交给审查者。描述应说明触发问题、修改后行为和验证证据；“优化代码”不足以支持审查。Issue 固定问题和验收，PR 固定实现和证据。具体协作方法见 [科学软件协作](../05-research-engineering/02-scientific-software-collaboration.md)。

## Build Graph

CMake 描述目标和依赖，配置阶段生成构建系统，构建阶段才编译和链接。将下面的测试程序保存为 `mean.cpp`；程序内部用容差比较均值，再验证空输入确实抛出指定异常，任何契约失败均返回非零退出码。

```cpp
#include <cmath>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <vector>
double mean(const std::vector<double>& values) {
    if (values.empty()) throw std::invalid_argument("empty input");
    return std::accumulate(values.begin(), values.end(), 0.0) / values.size();
}
int main(int argc, char**) {
    if (std::abs(mean({2., 4., 6.}) - 4.) > 1e-12) return 1;
    bool rejected = false;
    try { (void)mean({}); } catch (const std::invalid_argument&) { rejected = true; }
    if (!rejected) return 2;
    std::cout << "4\n";
    return argc > 1 ? 3 : 0; // 负向演练仍输出4，但必须被CTest判失败。
}
```

```cmake
cmake_minimum_required(VERSION 3.20)
project(ams_mean LANGUAGES CXX)
add_executable(mean mean.cpp)
target_compile_features(mean PRIVATE cxx_std_17)
target_compile_options(mean PRIVATE -Wall -Wextra)
enable_testing()
add_test(NAME mean_and_empty COMMAND mean)
option(AMS_NEGATIVE_TEST "Enable deliberate CTest failure" OFF)
if(AMS_NEGATIVE_TEST)
    add_test(NAME deliberate_failure COMMAND mean --fail)
endif()
```

执行 `cmake -S . -B build -DCMAKE_BUILD_TYPE=Debug`、`cmake --build build`、`ctest --test-dir build --output-on-failure`，正常测试应通过。再配置独立目录 `cmake -S . -B negative -DAMS_NEGATIVE_TEST=ON`，构建后执行 `ctest --test-dir negative -R deliberate_failure --output-on-failure`：程序虽然输出4，但返回3，CTest必须失败。不要为此设置WILL_FAIL或正则通过条件；失败是这次演练的预期证据，不能把它混进正常绿色流水线。

`PASS_REGULAR_EXPRESSION` 匹配时会忽略普通退出码，因此不能用“输出含4”证明空输入测试通过。单文件和多文件例子均以退出码验收，[CMake 官方说明](https://cmake.org/cmake/help/latest/prop_test/PASS_REGULAR_EXPRESSION.html)解释了这一行为。

## Build a Multi-file Project Step by Step

单文件编译把“声明、定义和链接”藏在同一次命令中。交付目录的 `examples/multifile/` 将均值函数拆为头文件、实现和调用者：`include/mean.hpp` 只声明函数，`src/mean.cpp` 定义求和与空集检查，`src/main.cpp` 调用。头文件告诉编译器怎么调用，却不能代替可链接实现。

进入该目录，执行 `cmake -S . -B build`，配置阶段登记库目标 `stats` 和程序目标 `mean`。构建 `cmake --build build` 时先分别编译两个源文件，再把程序目标与库链接。`target_include_directories(stats PUBLIC include)` 表示消费者也需要头文件路径；`target_link_libraries(mean PRIVATE stats)` 表示程序依赖库，省略它可能编译成功而链接失败。最后执行 `ctest --test-dir build --output-on-failure`，检查输出 4 和空输入拒绝。

这个工程是完整短例，而非 P1/P2/P3 的提前实现。尝试删除链接依赖并观察错误，再恢复；不要通过把所有 `.cpp` 用 `#include` 拼到一起绕过构建图。调试器需要符号；Sanitizer是编译插桩配合运行时检查的诊断工具，需要编译和链接支持，二者都是目标属性的一部分。项目 README 给出了逐步命令和应观察到的现象。

## Target Usage Requirements and Build Types

目标属性的传播决定消费者是否能正确编译。`PRIVATE` 只用于目标自身，`INTERFACE` 只提供给使用者，`PUBLIC` 同时用于两方。stats的公开头文件在include内，因此包含目录为PUBLIC；只有实现文件需要的诊断宏则为PRIVATE；纯头文件库可用INTERFACE目标传播要求。`target_link_libraries(mean PRIVATE stats)`使mean使用stats的要求，但不把stats作为mean的公开接口继续传播。

Debug通常保留调试信息、降低优化，方便逐句观察；Release通常启用优化并可能定义NDEBUG，所以不要用会被关闭的assert作为唯一测试判据。单配置生成器用`-DCMAKE_BUILD_TYPE=Debug`；多配置生成器构建时用`--config Debug`，运行CTest也要`-C Debug`。具体优化选项取决于工具链，二者不是语言标准规定的固定组合。

## Debugging & Memory Errors

调试先保留小输入和失败命令。GDB 在带调试符号的二进制上用断点暂停，通过 `bt` 查看调用栈、`print` 检查变量、`next` 逐行执行；优化可能让变量消失或语句重排，不能把调试器显示直接视为源代码执行顺序。崩溃位置可能只是更早内存破坏的结果。

AddressSanitizer（ASan）通过编译器插桩和运行库检测越界、释放后使用等错误。GCC/Clang 调试构建可加入 `-g -O1 -fsanitize=address -fno-omit-frame-pointer`，链接也要带 sanitizer 选项。检测通过不证明没有缺陷，只说明本次执行路径未触发已监测的问题；数据竞争需要不同工具和测试设计。

## A Concrete Debugging Session

在 `examples/multifile` 用Debug配置构建后，可在GDB依次输入 `break mean`、`run`、`print values.size()`、`next`、`bt`。断点先让程序停在均值计算入口，检查样本数，再单步到求和；调用栈显示main如何进入mean。空输入测试抛异常时，可用 `catch throw` 停在抛出点，确认是预期边界而非误将所有异常当崩溃。

阅读ASan报告时先看错误类别（例如heap-use-after-free），再看本次非法访问栈、此前释放栈和原分配栈。第一条栈定位症状，后两条帮助解释对象生命期为何结束。地址附近的十六进制影子字节不是业务数据，不要只盯着崩溃行反复加空指针判断。报告格式依编译器版本变化，不能用一张固定输出截图代替理解。下一节用独立的故意错误文件实际生成报告。


## Diagnose a Real AddressSanitizer Failure

`examples/debugging/asan-bug.cpp`先分配一个整数，释放后再次读取，故意违反生命周期。执行`g++ -g -O1 -fsanitize=address -fno-omit-frame-pointer asan-bug.cpp -o asan-bug`，然后`ASAN_OPTIONS=detect_leaks=0 ./asan-bug`。程序应非零退出；本版原始输出保存在`validation/asan-1.0.1.log`。报告中的heap-use-after-free访问栈对应解引用，freed by对应delete，previously allocated对应new。修复是让所有使用都发生在所有权有效期内，而不是屏蔽诊断；本例的修复文件改用unique_ptr并在离开作用域前读取。

## Reproduce and Locate a Real Fault

交付的 `examples/debugging/bug.cpp` 故意把12除以0，用于诊断练习，不是可用于生产的均值实现。在该目录执行 `g++ -g -O0 bug.cpp -o bug`，再执行 `gdb -q -batch -x gdb.commands ./bug`。命令文件先break average，run后print两个参数和bt，再continue观察信号和第二次调用栈。

本次WSL x86-64实测输出的关键部分如下（省略地址等不稳定细节，完整原始记录见交付目录 `validation/gdb-1.0.1.log`）：

```text
Breakpoint 1, average (sum=12, count=0) at bug.cpp:3
3       return sum / count;
$1 = 12
$2 = 0
#0  average (sum=12, count=0) at bug.cpp:3
#1  ... in main () at bug.cpp:7
Program received signal SIGFPE, Arithmetic exception.
```

断点在出错前已显示count为0，栈指出main如何传入它。继续后SIGFPE说明本次平台在整数除零处停止；C++对整数除零属于未定义行为，不能要求所有平台都产生同一种信号。修复应明确空输入契约，而不是捕获一个偶然信号继续计算。

`fixed.cpp` 在count不为正时抛invalid_argument，调用者验证边界被拒绝，再检查12/3得到4。`scripts/test_debugging.py` 已实际编译两份程序，运行GDB并核对参数、栈、信号和修复输出。GDB批处理命令同样可以逐条手动输入；用该过程练习“重现 → 出错前断点 → 检查输入 → 定位调用者 → 验证修复”。

## Test Layers & Continuous Integration

单元测试检查纯函数契约，例如空样本拒绝、CRC 错包识别；集成测试检查模块间协议，例如发送端拆成多个片段时接收端仍能还原记录。测试不能只重复实现公式，要用独立已知答案、边界和故障输入。网络测试设置截止时间并绑定环回地址，失败也必须关闭线程和套接字。

Continuous Integration（CI）在每次变更中从干净环境安装依赖、运行文档校验和必要测试，再构建站点。CI 的价值是避免依赖开发者机器的偶然状态；成功仍不代表目标硬件兼容。项目中的 `.github/workflows/docs.yml` 只执行验证，不会发布站点。

## Engineering Applications & Self-check

接手项目时先读 README、构建入口、测试和一个最小数据路径，再改代码。若本地通过而 CI 失败，比较工作目录、依赖、文件大小写、时区及是否漏提交数据。工具链提供证据链，实验参数与数据版本由 [可复现科学计算](../05-research-engineering/01-reproducible-computing.md) 补齐。

## Sources

- [Pro Git 版本控制指南](https://git-scm.com/book/en/v2)：提交、分支、Merge 与 Rebase。
- [CMake 教程](https://cmake.org/cmake/help/latest/guide/tutorial/index.html)：目标式构建。
- [GDB 调试手册](https://sourceware.org/gdb/current/onlinedocs/gdb.html/)：调试语义。
- [Clang 地址消毒器文档](https://clang.llvm.org/docs/AddressSanitizer.html)：检测范围与编译要求。

## Learning Connections

[Domain Overview](index.md) · [Previous: Python for Scientific Computing](03-python-scientific-computing.md) · [Next: Data Storage & SQL Basics](05-data-storage-sql.md)
