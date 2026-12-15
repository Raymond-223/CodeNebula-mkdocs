---
title: AMS Computing — Software & Data Systems
---

# AMS Computing — Software & Data Systems

## Purpose

这是一套面向 AMS 短期交流准备的计算机知识库：从编程与数据模型出发，理解科学分析、地面监控及设备软件协作。正文以中文解释，标题与导航使用英文，术语在首次使用处保留英文。目标是建立能解释真实软件问题的最小充分知识体系，而非收集 API 名称。

## Start Here

先读 [面向 AMS 的计算机学习路线](00-overview/index.md) 理解工作范围与学习路线。具备大学程序设计基础者可从环境和工具链快速检查，再优先学习 科学数据 与 监控系统。每篇正文围绕一个问题，提供机制、例子、适用条件和来源；前后篇链接构成连续路径。

| 知识域 | 核心问题 | 章节数 |
|---|---|---|
| [基础知识——编程与工程](01-foundations/index.md) | 如何可靠开发与诊断程序？ | 5 |
| [科学数据——科学计算与分析](02-scientific-data/index.md) | 如何从文件得到可信结论？ | 5 |
| [监控系统——实时软件系统](03-monitoring-systems/index.md) | 如何持续理解设备状态？ | 5 |
| [数据采集与硬件接口——设备集成](04-daq-hardware-interface/index.md) | 如何让设备数据可靠进入软件？ | 5 |
| [科研工程——科学软件工程](05-research-engineering/index.md) | 如何让工作可交接、可复现？ | 3 |

## Practice & Evidence

[综合实践项目](projects/index.md) 提供三个待实施任务书：分析工具、实时监控、设备采集模拟器。先学到对应章节再实现；任务书包含架构、阶段和验收矩阵，本阶段没有实现三套完整项目。

所有模拟样本和系统图均用于教学，不代表真实 AMS 数据或内部系统。公开背景仅来自[校方项目通知](https://bjb.xjtu.edu.cn/info/1011/4623.htm)，版本和生产接口需要在真实任务中确认。本站组织方式参考 [CodeNebula](https://github.com/Raymond-223/CodeNebula-mkdocs)，技术正文重新撰写。

## Use This Knowledge Base

读完一章应能回答其自查问题，并运行适合当前平台的短例子。遇到未知错误先沿数据路径定位边界，再修改最小模块。每次运行保留输入、参数和结果证据；项目搭建及验证命令见交付根目录的 README。
