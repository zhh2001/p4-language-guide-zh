# P4 语言中文教程

这份教程介绍 P4<sub>16</sub> 的语法、架构接口和控制平面，并用 BMv2 实验说明报文如何被解析、匹配和转发。正文以 V1Model 为主，后面介绍 P4Runtime，以及 PSA、TNA 的接口与使用条件。

阅读前最好了解 Ethernet、IPv4 和基本路由，并熟悉 Linux 命令行。没有接触过 P4，可以从环境搭建和 Hello P4 开始。已有实验环境，也可以直接查阅需要的章节。

[章节目录](#章节目录) · [实验说明](./examples/README.md) · [语法与编译速查](./appendix/E-语法与编译速查.md) · [术语表](./appendix/B-术语表.md) · [官方规范](./appendix/C-学习资源.md#c1-官方规范与参考) · [常见问题](./appendix/D-常见问题.md)

## 从哪里开始

先按[第 1 章](./docs/01-环境搭建.md)准备工具链。已有环境时，在仓库根目录执行：

```bash
sudo bash examples/check-env.sh
```

自检脚本编译 Hello P4，再发送一帧报文，检查 BMv2 是否从入端口原样返回。结束时会清理本次创建的资源。随后可按需检查 [P4Net 基础网络](./docs/01-环境搭建.md#144-验证-p4net-基础网络)或准备 [P4Runtime 客户端环境](./docs/15-P4Runtime控制平面.md#154-python-客户端环境)。

学习时可以把阅读和实验穿插起来：

1. 读第 1~3 章，运行 Hello P4，先看清入端口、出端口和收到的帧。
2. 读第 4~9 章，掌握类型、Parser、Control、表与 Deparser，再查看 L2 示例中的单播和泛洪处理。
3. 读第 10~13 章，结合 IPv4 路由、ACL 和 ECMP 示例，区分语言规则、架构接口与目标行为。
4. 读第 14~16 章，练习编译、配置与调试，再了解 P4Runtime 和其他架构。ECMP 示例提供 Thrift 与 P4Runtime 两种配置方式，可作对照。

想集中练习控制平面编程，可以做 [P4Runtime 中文教程](https://github.com/zhh2001/p4runtime-cn-labs)的实验。带内网络遥测的原理和报文格式见[个人站的 INT 笔记](https://zhh2001.github.io/sdn/int)。

## 章节目录

### 入门与环境

| 章节 | 内容 |
| --- | --- |
| [01 · 环境搭建](./docs/01-环境搭建.md) | Ubuntu 工具链、Python 依赖、编译与运行自检 |
| [02 · P4 概述与核心概念](./docs/02-P4概述.md) | 语言、架构、目标，以及数据平面与控制平面的分工 |
| [03 · 第一个 P4 程序](./docs/03-第一个P4程序.md) | Hello P4 报文反射与逐帧验证 |

### 语言核心

| 章节 | 内容 |
| --- | --- |
| [04 · 语法基础](./docs/04-语法基础.md) | 标识符、字面量、运算符与语句 |
| [05 · 类型系统](./docs/05-类型系统.md) | 整数、报头、结构体、报头联合与报头栈 |
| [06 · Parser 解析器](./docs/06-Parser解析器.md) | 状态、`select`、`extract`、`verify` 与解析错误 |
| [07 · 控制块与动作](./docs/07-控制块与动作.md) | `control`、`action`、参数方向与调用 |
| [08 · 匹配动作表](./docs/08-匹配动作表.md) | 匹配键、动作、默认动作、优先级与表项 |
| [09 · Deparser 反解析器](./docs/09-Deparser反解析器.md) | `emit`、报头有效位与输出报文构造 |

### 架构与数据平面

| 章节 | 内容 |
| --- | --- |
| [10 · 架构与包](./docs/10-架构与包.md) | 架构声明、接口约束、泛型与程序装配 |
| [11 · V1Model 架构](./docs/11-V1Model架构.md) | 元数据、处理顺序、丢弃与报文复制 |
| [12 · 外部对象 Extern](./docs/12-外部对象Extern.md) | 计数器、计量器、寄存器、哈希与校验和 |
| [13 · 注解与高级特性](./docs/13-注解与高级特性.md) | 注解、原子性、编译期断言与值集合 |

### 工具与控制平面

| 章节 | 内容 |
| --- | --- |
| [14 · BMv2 编译与运行](./docs/14-BMv2编译与运行.md) | 编译产物、交换机启动、拓扑、配置与抓包 |
| [15 · P4Runtime 控制平面](./docs/15-P4Runtime控制平面.md) | P4Info、主控仲裁、流水线与表项配置、Packet I/O |
| [16 · PSA 与 TNA 简介](./docs/16-PSA与TNA简介.md) | PSA 转发实验、TNA/PNA 概览与架构迁移 |

### 附录

- [A · 核心库 core.p4 解析](./appendix/A-核心库core.p4解析.md)
- [B · 术语表](./appendix/B-术语表.md)
- [C · 学习资源与规范版本](./appendix/C-学习资源.md)
- [D · 常见问题与调试方法](./appendix/D-常见问题.md)
- [E · 语法与编译速查](./appendix/E-语法与编译速查.md)

## 配套实验

五个编号示例使用 V1Model 与 BMv2，由各自的 `run.sh` 完成编译、网络创建和验证。脚本直接使用 Linux network namespace 与 veth，按各例需要配置表项或多播组，默认验证结束后清理资源。用 P4Net 管理拓扑的方法见 [14.4.2 节](./docs/14-BMv2编译与运行.md#1442-用-p4net-管理同一拓扑)。

| 示例 | 实验内容 |
| --- | --- |
| [01 · Hello P4](./examples/01-hello/README.md) | 从入端口原样返回报文，检查内容与输出端口 |
| [02 · L2 静态转发](./examples/02-l2-switch/README.md) | 静态单播、未知目的地址泛洪及回源副本过滤 |
| [03 · IPv4 静态路由](./examples/03-ipv4-router/README.md) | LPM 查找、下一跳选择、MAC 改写与 TTL、校验和更新 |
| [04 · IPv4 ACL](./examples/04-acl/README.md) | 五元组三元匹配、规则优先级与计数，允许后查二层表 |
| [05 · ECMP](./examples/05-ecmp/README.md) | CRC32 选路与同流稳定性，对照 Thrift、P4Runtime 配置 |
| [VSS 架构参考](./examples/vss/README.md) | VSS 架构接口、四表处理流程与 `p4test` 静态检查 |
| [TCP 选项解析](./examples/tcp-options/README.md) | 报头联合体栈、长度检查、预读与可变长提取 |

Hello P4 逐字节比较从同一端口返回的帧，ECMP 检查报文是否到达预期的下一跳，并核对 MAC、TTL 和校验和。VSS 和 TCP 选项分别作为架构与子解析器阅读示例，使用 `p4test` 检查语言规则。运行入口与依赖汇总见[示例总览](./examples/README.md)，各例 README 说明拓扑、输入范围、配置方法与验证预期。

## 工具与环境

[第 1 章](./docs/01-环境搭建.md)给出 Ubuntu 24.04 的工具链安装步骤和验证环境。

| 工具 | 在教程中的用途 |
| --- | --- |
| `p4c-bm2-ss` | 将 V1Model 程序编译为 BMv2 JSON，按需生成 P4Info |
| `p4test` | 检查 P4 语言与类型规则，用于 VSS 等架构阅读示例 |
| `simple_switch`、`simple_switch_CLI` | 运行 V1Model 程序，通过 Thrift 配置表项和多播组 |
| `simple_switch_grpc`、Python 客户端 | P4Runtime 配置、表项读写与 Packet I/O 实验 |
| `ip`、`ping`、`tcpdump` | 创建网络、检查连通性和抓包 |
| P4Net | 第 1 章的两主机自检和第 14 章的交互式拓扑实验 |

## 参与修改

文字、代码或实验结果有疑问，可以在仓库的 Issues 中讨论。报告实验问题时，请附上运行命令、工具版本和报错输出，说明是在编译、配置还是收发报文时遇到问题。

提交修改时，请注意以下几点：

- 直接写明语言和架构规则，引用具体条款时附上链接。术语参考[附录 B](./appendix/B-术语表.md)。
- 完整示例应给出编译或运行方法，以及实际检查结果。代码片段需交代所依赖的上下文，预期失败的例子应说明原因。
- 区分静态检查、功能验证与性能测量，注明目标和影响复现的环境条件。
- 相关说明尽量链接到仓库内的章节。需要外部资料时，优先引用正式规范或固定版本。

## 许可

本项目使用 [MIT License](./LICENSE)。
