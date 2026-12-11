# 附录 C · 学习资源清单

## C.1 官方规范与参考

| 资料 | 本教程采用的版本 | 查阅用途 |
| --- | --- | --- |
| P4_16 Language Specification | 1.2.5 | 类型、表达式、Parser、Control、表和核心库的语言语义 |
| P4Runtime Specification | 1.4.1 | P4Info、实体读写、仲裁、流水线配置与异步消息 |
| PSA Specification | 1.2 | 可移植交换机架构的接口、报文路径与 extern 行为 |
| PNA Specification | 0.7，工作草案 | 面向网卡的可编程块、接口与处理流程 |

其他版本见 [P4 规范目录](https://p4.org/specifications/)。

V1Model 的处理块、元数据和 extern 声明可查 [`v1model.p4`](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/p4include/v1model.p4)。BMv2 的运行行为可查[代码仓库一节](#c4-代码仓库)中的 `simple_switch` 说明。

## C.2 入门教程与练习

本教程的配套程序与运行步骤见[示例总览](../examples/README.md)。

- [P4 Cases](https://github.com/zhh2001/p4-cases) 提供中文数据平面案例，配有 P4 程序、Go 控制器、P4Net 拓扑和报文验证脚本。可以从 [L2 静态转发](https://github.com/zhh2001/p4-cases/tree/main/03_l2_forwarding_switch) 开始，再做 [ECMP 多路径](https://github.com/zhh2001/p4-cases/tree/main/09_ecmp_hash) 或 [INT 遥测](https://github.com/zhh2001/p4-cases/tree/main/06_int)。Go、P4Net 等运行依赖见该仓库说明。
- [P4Runtime 中文实战教程](https://github.com/zhh2001/p4runtime-cn-labs) 用 P4Net、BMv2 和 Python 练习控制平面。先做[安装流水线](https://github.com/zhh2001/p4runtime-cn-labs/tree/main/labs/01-pipeline)和[表项配置](https://github.com/zhh2001/p4runtime-cn-labs/tree/main/labs/02-table-entry)，再验证 [Packet I/O 与控制器仲裁](https://github.com/zhh2001/p4runtime-cn-labs/tree/main/labs/07-stream-arbitration)。

## C.3 论文与阅读重点

### 基础

- Pat Bosshart 等，[P4: Programming Protocol-Independent Packet Processors](https://doi.org/10.1145/2656877.2656890)，*ACM SIGCOMM Computer Communication Review*，44(3)，87~95，2014。介绍协议无关、目标无关与可重配置的早期设计目标。
- Lavanya Jose 等，[Compiling Packet Programs to Reconfigurable Switches](https://www.usenix.org/conference/nsdi15/technical-sessions/presentation/jose)，*NSDI 2015*。讨论表之间的依赖和存储容量如何约束硬件流水级的分配。

### 网内计算与系统实践

- Xin Jin 等，[NetCache: Balancing Key-Value Stores with Fast In-Network Caching](https://doi.org/10.1145/3132747.3132764)，*SOSP 2017*，121~136。用交换机缓存热点键值，讨论缓存一致性以及交换机与服务器的分工。[作者稿](https://sns.cs.princeton.edu/assets/papers/2017-sosp-jin.pdf)
- Huynh Tu Dang 等，[P4xos: Consensus as a Network Service](https://doi.org/10.1109/TNET.2020.2992106)，*IEEE/ACM Transactions on Networking*，28(4)，1726~1738，2020。用可编程交换机处理部分 Paxos 协议逻辑，讨论状态存储与故障处理。

### 程序验证

- Radu Stoenescu 等，[Debugging P4 Programs with Vera](https://doi.org/10.1145/3230543.3230548)，*SIGCOMM 2018*，518~532。用符号执行检查 P4 程序及其表项配置，覆盖解析、反解析和转发属性。

### INT 与遥测

- Henghua Zhang 等，[TT-INT: A Time-Threshold-Based Lightweight In-Band Network Telemetry Scheme for P4-Enabled Programmable Networks](https://doi.org/10.1109/TNSM.2026.3688086)，*IEEE Transactions on Network and Service Management*，23，4335~4354，2026。按流的时间阈值和单包条目上限决定各跳是否追加遥测记录，评估附加开销与路径变化检测的取舍。[BMv2 基础实现与测试](https://github.com/zhh2001/TT-INT)
- Changhoon Kim 等，In-band Network Telemetry via Programmable Dataplanes，*SIGCOMM 2015* 产业演示（作者稿）。以软件交换机为原型，展示用 P4 采集队列等内部状态并定位时延问题。
- Shaofei Tang 等，[Sel-INT: A Runtime-Programmable Selective In-Band Network Telemetry System](https://doi.org/10.1109/TNSM.2019.2953327)，*IEEE Transactions on Network and Service Management*，17(2)，708~721，2020。研究如何在运行时选择遥测采样率和数据类型，原型基于 POF 和扩展的 Open vSwitch。

## C.4 代码仓库

### 编译、运行与拓扑

| 仓库 | 用途与使用条件 |
| --- | --- |
| [p4lang/p4c](https://github.com/p4lang/p4c) | P4 编译器前端与多个目标后端。构建时按所需目标选择后端与依赖 |
| [p4lang/behavioral-model](https://github.com/p4lang/behavioral-model) | BMv2 软件交换机框架 |
| [zhh2001/p4net](https://github.com/zhh2001/p4net) | 创建 Linux 实验拓扑、启动 BMv2，并在交互终端通过 P4Runtime 配置交换机 |

### 控制平面与测试

| 仓库 | 用途与使用条件 |
| --- | --- |
| [p4lang/p4runtime](https://github.com/p4lang/p4runtime) | P4Runtime 规范与 Protobuf 接口定义，可在对应版本中查找 RPC 和消息字段 |
| [p4lang/p4runtime-shell](https://github.com/p4lang/p4runtime-shell) | 交互式 P4Runtime 客户端，通过目标的 P4Runtime 服务读写表项和其他实体 |
| [opennetworkinglab/onos](https://github.com/opennetworkinglab/onos) | 通过设备驱动和 pipeconf 对接 P4 流水线的 SDN 控制器，配套实例见[硬件与部署资料](#c7-硬件与部署资料) |
| [p4lang/ptf](https://github.com/p4lang/ptf) | Packet Test Framework，用测试脚本发包并检查出端口和报文内容 |
| [p4c 中的 P4Tools](https://github.com/p4lang/p4c/tree/main/backends/p4tools) | P4Testgen 生成测试用例，P4Smith 生成随机 P4 程序。按目标和构建选项选用 |

### 研究应用

[p4lang/p4app-switchML](https://github.com/p4lang/p4app-switchML) 用网内聚合加速分布式训练中的 Allreduce。仓库包含 TNA 交换机程序、通过 BF Runtime 管理交换机的控制器，以及与训练框架对接的端侧库。

## C.5 中文资料

- 中文动手练习见[配套教程与案例](#c2-入门教程与练习)。
- [《用 P4 对数据平面进行编程》](https://yuba.stanford.edu/~nickm/papers/cccf.pdf) 由 Nick McKeown、Changhoon Kim 撰写，高荣新（Ron Kao）翻译，发表于《中国计算机学会通讯》2016 年 7 月。文章介绍可编程数据平面的早期背景，语言细节见 [P4_16 规范](#c1-官方规范与参考)。
- [附录 B · 术语表](B-术语表.md) 收录本教程的中英术语和代码标识符，便于查找对应章节。

## C.6 配套书籍

Larry Peterson、Carmelo Cascone、Brian O'Connor、Thomas Vachuska、Bruce Davie 合著的 [Software-Defined Networks: A Systems Approach](https://sdn.systemsapproach.org/) 可在线阅读。第 4 章讲可编程交换机和 P4，第 5 章通过 Stratum 介绍 P4Runtime，第 6、7 章讲 ONOS 和叶脊交换网络。[v2.0 源码](https://github.com/SystemsApproach/SDN)

## C.7 硬件与部署资料

- [Open P4Studio](https://github.com/p4lang/open-p4studio) 提供 Tofino 软件模型、模型运行所需的驱动、BF Runtime 接口和 PTF 示例。
- [stratum/fabric-tna](https://github.com/stratum/fabric-tna) 包含 SD-Fabric 的 TNA 程序、ONOS pipeconf 和 PTF 测试，另有用于开发测试的 V1Model 程序。

部署前核对芯片型号、架构、SDK 和控制接口。功能可先在模型中验证，转发性能在实机上测量。

## C.8 如何提问与报告问题

1. 语言理解、工具使用和实验设计问题，可先搜索 [P4 Forum](https://forum.p4.org/) 中的相关讨论。
2. 能稳定复现的工具缺陷，按项目指引报告到对应仓库，例如 [p4c Issues](https://github.com/p4lang/p4c/issues) 或 [BMv2 Issues](https://github.com/p4lang/behavioral-model/issues)。
3. 本教程的文字、示例或步骤问题，可提交到[本仓库 Issues](https://github.com/zhh2001/p4-language-guide-zh/issues)。

报告工具问题时，附上以下信息。

- 预期行为与实际结果，包括输入报文和期望输出。
- 最小 P4 程序、表项配置，以及完整的编译和启动命令。
- 语言版本、架构、目标程序、工具版本或源码提交号。
- 涉及拓扑时的端口映射，涉及运行时问题时的相关日志和 PCAP。
- 已做过哪些检查，以及每一步得到的结果。

错误信息和命令尽量贴成文本，外部示例同时附上文件路径和提交号。
