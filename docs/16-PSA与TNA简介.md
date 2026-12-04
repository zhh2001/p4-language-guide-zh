# 16 · PSA 与 TNA 简介

本章介绍 PSA、TNA、PNA 的处理模型，并通过 BMv2 双端口实验说明从 V1Model 迁移到 PSA 时需要处理的接口与报文语义。

PSA 和 PNA 部分分别采用 [PSA 1.2 规范](https://p4.org/wp-content/uploads/sites/53/p4-spec/docs/PSA-v1.2.html)和 [PNA 0.7 工作草案](https://p4.org/wp-content/uploads/sites/53/p4-spec/docs/PNA-v0.7.html)。TNA 部分采用公开的接口与工具链文档。

## 16.1 为什么要了解其他架构

V1Model 提供了本教程前面使用的 Parser、控制块、校验和块、Deparser 和 extern 接口。它沿用了 P4_14 的交换机处理模型，在 BMv2 上有明确的实现语义，适合学习和软件实验。`digest`、克隆等接口的细节见[第 11 章](11-V1Model架构.md)和[第 12 章](12-外部对象Extern.md)。

P4₁₆ 将语言与架构分开，迁移前需要回答三个问题：

1. 目标编译器接受哪一种架构、哪一版头文件？
2. 该实现支持哪些报文路径、extern 和控制平面操作？
3. 表容量、字段位宽、状态访问和流水线依赖是否能映射到目标资源？

PSA 规定交换机的公共接口与行为，目的是提高符合该架构的实现之间的可移植性。TNA 则针对 Tofino 的处理能力定义接口，程序按所选目标采用相应架构。

## 16.2 PSA 概览

PSA（Portable Switch Architecture，可移植交换机架构）由 P4.org 架构工作组定义，规定了可编程块的接口、报文路径和常用 extern 的行为。

### 16.2.1 流水线与报文重解析

PSA 包含六个 P4 可编程块，以及 PRE、BQE 两个固定功能块。普通报文的处理路径可简化为：

```text
端口 → IngressParser → Ingress → IngressDeparser → PRE
                                                    ↓
端口 ← BQE ← EgressDeparser ← Egress ← EgressParser ←
```

PRE（Packet Replication Engine）承担多播、克隆相关的复制处理，BQE（Buffering Queuing Engine）位于 egress 之后，承担输出缓冲与排队。二者是固定功能块，由控制平面配置和报文元数据选择架构规定的行为。

普通单播或多播报文进入 `EgressParser` 时，字节流由 `IngressDeparser` 输出的报头和 `IngressParser` 未提取的负载组成。`EgressParser` 重新提取报头并建立有效位。两侧可以共用 `headers_t` 类型和解析代码。实测在 Ingress 修改 EtherType 后，`EgressParser` 会按改写后的值选择解析分支。

架构向 `EgressParser` 提供出端口 `istd.egress_port` 和路径 `istd.packet_path`。普通单播的路径为 `NORMAL_UNICAST`，普通多播为 `NORMAL_MULTICAST`。程序可在 `IngressDeparser` 中写入 `normal_meta`，接收值的是 `EgressParser` 的同名参数。对 `normal_meta` 的赋值须置于只在 `psa_normal(istd)` 成立时执行的分支。

Resubmit 重新处理本次 ingress parser 收到的原始报文字节，recirculate 则在 egress deparser 之后，把重组后的报文送回 ingress parser。

克隆、resubmit 和 recirculate 分别使用各自的用户元数据参数。Deparser 通过 `psa_clone_i2e` 等函数判断何时填写对应的输出。

本节实测的 `p4c-bm2-psa` 后端会拒绝在 Deparser 中调用 `psa_normal` 或使用 `if`，诊断为 `unsupported`。[16.6.2 节的双端口示例](#1662-一个完整的双端口示例)使用空的路径元数据结构。

### 16.2.2 输入、输出元数据

下表列出迁移时常用的 PSA 元数据，完整字段见目标工具链的 `psa.p4`。

| 类型 | 主要字段与用途 |
| ---- | -------------- |
| `psa_ingress_parser_input_metadata_t` | `ingress_port`、`packet_path`，提供入端口与到达路径 |
| `psa_ingress_input_metadata_t` | 除入端口和路径外，Ingress 还可读取 `ingress_timestamp`、`parser_error` |
| `psa_ingress_output_metadata_t` | `drop`、`egress_port`、`multicast_group`、`class_of_service`、克隆与重提交字段 |
| `psa_egress_parser_input_metadata_t` | `egress_port`、`packet_path`，提供出端口与到达路径 |
| `psa_egress_input_metadata_t` | 除出端口和路径外，Egress 还可读取 `instance`、`class_of_service`、`egress_timestamp`、`parser_error` |
| `psa_egress_output_metadata_t` | `drop` 与克隆字段 |
| `psa_egress_deparser_input_metadata_t` | `egress_port`，供 EgressDeparser 读取 |

`packet_path` 用于区分 `NORMAL`、`NORMAL_UNICAST`、`NORMAL_MULTICAST`、`CLONE_I2E`、`CLONE_E2E`、`RESUBMIT`、`RECIRCULATE` 等到达路径。

Ingress 和 Egress 分别从各自的输入元数据 `istd.parser_error` 读取对应 Parser 的解析结果。以太网帧短于 14 字节时，提取以太网头会失败，Ingress 读到 `error.PacketTooShort`。如果报文已通过入口解析，`EgressParser` 提取后续报头时仍可能遇到字节不足，此时 Egress 读到自己的 `error.PacketTooShort`，此前成功提取的报头仍有效。

**Ingress 的 `ostd.drop` 初值为 `true`**。只设置 `ostd.egress_port` 时，Ingress 仍会丢弃报文。普通单播可调用 `send_to_port(ostd, port)`，它写入 `egress_port`，将 `drop` 设为 `false`，并将 `multicast_group` 清零。已有的克隆和重提交请求继续参与路径选择。`ingress_drop(ostd)` 将 `drop` 设为 `true`。Ingress 结束时先处理克隆请求，再根据 `drop` 决定是否继续重提交或正常转发。

**Egress 的 `ostd.drop` 初值为 `false`**。`egress_drop(ostd)` 将它设为 `true`，使当前报文在 Egress 被丢弃。

`PortId_t` 等架构类型的底层位宽由实现选择。本机 BMv2 头文件将 `PortId_t` 定义为以 `bit<32>` 为底层的新类型，示例用 `(PortId_t) 1` 显式构造端口值。涉及控制平面表示时，还需按架构文件中的类型翻译声明处理。

### 16.2.3 顶层 package

`PSA_Switch` 将两个流水线实例和两个固定功能块装配为 `main`。按位置传参时，顺序为入口流水线、PRE、出口流水线、BQE。

```p4
package PSA_Switch<IH, IM, EH, EM, NM, CI2EM, CE2EM, RESUBM, RECIRCM>(
    IngressPipeline<IH, IM, NM, CI2EM, RESUBM, RECIRCM> ingress,
    PacketReplicationEngine pre,
    EgressPipeline<EH, EM, NM, CI2EM, CE2EM, RECIRCM> egress,
    BufferingQueueingEngine bqe);
```

`IngressPipeline` 和 `EgressPipeline` 的三个位置参数依次是 Parser、Control 和 Deparser 实例。入口的三个实例共用报头类型 `IH` 和用户元数据类型 `IM`，出口的三个实例共用 `EH` 和 `EM`。入口和出口可以各自定义报头与用户元数据类型。

两个流水线还要对齐三条路径的元数据类型，分别是普通路径的 `NM`、Ingress 到 Egress 克隆的 `CI2EM` 和再循环的 `RECIRCM`。重提交的 `RESUBM` 连接 `IngressDeparser` 与 `IngressParser`，Egress 到 Egress 克隆的 `CE2EM` 连接 `EgressDeparser` 与 `EgressParser`。以普通路径为例，`IngressDeparser` 和 `EgressParser` 的 `normal_meta` 须使用同一个结构类型。分别声明两个字段相同的结构也会触发 `Cannot unify`。

[16.6.2 节的双端口示例](#1662-一个完整的双端口示例)使用空结构作为各路径的元数据类型。编译器根据六个可编程块的签名推断类型参数，示例中直接传入实例即可。

### 16.2.4 Extern 接口与调用位置

| PSA 接口 | 需要注意的语义 |
| -------- | ------------ |
| `Counter<W, S>` | `count(index)` 更新指定项，构造时可选择包数、字节数或两者。`W` 是计数值类型，`S` 是索引类型 |
| `DirectCounter<W>` | 通过 `psa_direct_counter` 绑定表，在该表的动作中调用 `count()` 更新对应表项的计数 |
| `Meter<S>` | `execute(index)` 按索引计量，`execute(index, color)` 还考虑报文已有的颜色，两者都返回 `PSA_MeterColor_t` |
| `DirectMeter` | 通过 `psa_direct_meter` 绑定表，在该表的动作中调用 `execute()` 或 `execute(color)` |
| `Register<T, S>` | `read(index)` 返回 `T` 类型的值，`write(index, value)` 更新指定项。构造时可指定初值，省略时初值未定义 |
| `Hash<O>` | `get_hash(data)` 返回 `O` 类型的哈希值。`get_hash(base, data, max)` 对哈希值按 `max` 取模，再加 `base` |
| `Checksum<W>` | 构造时选择算法，`update(data)` 提供待计算的数据，`get()` 返回类型为 `W` 的校验值 |
| `InternetChecksum` | `get()` 返回 16 位反码校验和，可用 `add` 和 `subtract` 增量更新 |
| `Digest<T>` | `pack(data)` 将一条类型为 `T` 的摘要交给目标，由目标送往控制平面 |
| `ActionProfile` | 表项引用控制面配置的动作成员，多条表项可复用同一个成员 |
| `ActionSelector` | 表项可引用成员或组，引用组时选一个成员执行，可用于 ECMP |

在 PSA 中，`Digest` 的实例和 `pack` 调用放在 `IngressDeparser`。两侧的 Parser 和 Deparser 都可以使用 `Checksum` 和 `InternetChecksum`。计数器、计量器和寄存器放在 Ingress 或 Egress 控制块内。

本章使用的 `p4c-bm2-psa` 在 `IngressDeparser` 拒绝了 `Digest.pack`，也在两侧的 Parser 和 Deparser 拒绝了 `Checksum.update`。将 `Digest.pack` 放入 Ingress 或 Egress 控制块的测试能生成 JSON，`psa_switch` 加载时会因 `generate_digest` 的参数个数不符而退出。

PSA 的 `InternetChecksum` 状态按包独立。本章的 `psa_switch` 在省略 `clear()` 时会累加前面报文的数据。在 `EgressParser` 或 `EgressDeparser` 中，多个出方向工作线程可能交错操作同一个实例。双出端口实测中，即使每帧都调用 `clear()`，仍会出现错误的校验值。

本章的 `psa_switch` 在三种索引计数模式下都同时累计包数和字节数。使用 `psa_direct_counter` 的测试表能匹配并转发报文。生成的 JSON 缺少计数器绑定，Thrift 查询表项计数时返回 `COUNTERS_DISABLED`。

索引计量器配置速率后，实测包计量和字节计量均能返回绿、黄、红三种颜色。本章的 BMv2 将 `execute(index, color)` 当作 `execute(index)` 处理，实测传入 `RED` 也能返回 `GREEN`。`DirectMeter.execute()` 在编译时被 `p4c-bm2-psa` 拒绝。

本章的 `p4c-bm2-psa` 拒绝带初值的 `Register(size, initial_value)`。实验可在发包前通过 Thrift 写入初值，再在数据平面调用 `read` 和 `write`。

需要原子读改写时，应按[第 12 章](12-外部对象Extern.md)的方法明确寄存器操作的原子范围，并核对目标支持。

在本章的 BMv2 实测中，入向和出向控制块都能调用 `get_hash`。以单个字段为输入时，可用 `get_hash({field})`。直接写 `get_hash(field)` 会生成 JSON，交换机加载该文件时会报错。

动作配置和动作选择器通过 `psa_implementation` 绑定到表。下发表项时填写用于匹配的键，标为 `selector` 的字段按声明顺序参与组内成员选择的哈希计算。多播由 PRE 按组复制报文。

本章的 `p4c-bm2-psa` 将使用 `psa_implementation` 的测试表编译为普通表。通过 Thrift 下发成员或组引用时会返回 `WRONG_TABLE_TYPE`。改用 `implementation` 的对照用例会报 `Unknown table property`，保留这条警告时能按成员或组转发。对照用例将选择器的 `outputWidth` 分别设为 2 和 16，生成的哈希配置和逐帧出端口相同。

## 16.3 V1Model 与 PSA 对照

| 项目 | V1Model / 本教程的 BMv2 目标 | PSA |
| ---- | ------------------------------- | -------- |
| 可编程块 | Parser、VerifyChecksum、Ingress、Egress、ComputeChecksum、Deparser | ingress、egress 各有 parser、control、deparser |
| 普通路径的头部 | ingress 到 egress 传递已解析的头部状态 | ingress 反解析，egress 重新解析 |
| 架构元数据 | `standard_metadata_t` 集中提供 | 按阶段拆分输入与输出结构 |
| 普通单播 | `mcast_grp` 为 0 时，由 `egress_spec` 选择出端口 | `send_to_port(ostd, port)` 写入出端口，清除多播组和 `drop` |
| 多播 | 设置非零的 `mcast_grp` | `multicast(ostd, group)` 设置组号并清除 `drop` |
| 解析错误 | Ingress 和 Egress 都通过 `standard_metadata.parser_error` 读取入口 Parser 的结果 | Ingress 和 Egress 分别通过 `istd.parser_error` 读取本侧 Parser 的结果 |
| 摘要 | 在 Ingress 调用 `digest<T>(receiver, data)` | 在 `IngressDeparser` 实例化 `Digest<T>` 并调用 `pack(data)` |
| 本机编译、执行 | `p4c-bm2-ss`、`simple_switch` / `simple_switch_grpc` | `p4c-bm2-psa`、`psa_switch` |

`simple_switch` 在 Ingress 结束时优先处理非零的 `mcast_grp`。先调用 `mark_to_drop` 再写入有效组号，报文仍会按组复制。PSA 的 `drop` 优先于 `multicast_group`，在 `ingress_drop` 之后只写组号，报文仍会丢弃。把多播改为单播时，V1Model 需要清零 `mcast_grp`，PSA 的 `send_to_port` 已包含这一步。

两个目标都由控制平面配置 PRE 的多播组。同一组内，一个出端口可以对应多个复制标识，每个复制项各产生一份副本。V1Model 的 Egress 通过 `standard_metadata.egress_rid` 读取复制标识，PSA 的 Egress 通过 `istd.instance` 读取。发往空组或未配置的组时，均无报文输出。

两个 BMv2 目标都会把内建解析错误交给对应的控制块，由 P4 程序决定报文去向。迁移到 PSA 时，可在 Egress 检查重解析产生的错误，并用 `egress_drop(ostd)` 丢弃这类报文。

本章的 `p4c-bm2-psa` 生成的 JSON 未在 `errors` 列表登记自定义解析错误。实测 `IngressParser` 或 `EgressParser` 的 `verify` 触发自定义错误时，`psa_switch` 会在查找错误名时异常退出。

同一个 V1Model 程序可在两个 BMv2 目标上报摘要。`simple_switch` 通过通知套接字发送摘要，接收方通过 Thrift 确认。在 `simple_switch_grpc` 上，控制端用 P4Runtime 配置 `DigestEntry`，并在 `StreamChannel` 上接收和确认摘要，见[15.7 节的摘要接收流程](15-P4Runtime控制平面.md#157-典型模式l2-学习)。在 `simple_switch` 的对照用例中，只在 Egress 调用 `digest` 时编译和转发均成功，收到的摘要为零。

PSA、V1Model 等架构定义数据平面接口，P4Runtime 定义控制平面通信。本章的 `psa_switch` 实验使用文件收发。工具链对 PSA 摘要的限制见[16.2.4 节](#1624-extern-接口与调用位置)，BMv2 各目标的接口见[官方说明](https://github.com/p4lang/behavioral-model/blob/2bdd0b7b2b2ae89faf2720f2158e9842bc6d2dd2/targets/README.md)。

## 16.4 TNA：面向 Tofino 的架构

TNA（Tofino Native Architecture）描述 Tofino 的可编程处理接口，包括 intrinsic metadata、pipeline package 和硬件相关 extern。Tofino 2 工具链还提供 `t2na.p4`，所用接口应结合芯片型号、编译目标和 SDK 版本确定。

### 16.4.1 Pipeline 与物理 pipe

一个 TNA `Pipeline` 实例把 ingress 和 egress 各自的 Parser、Control 和 Deparser 装成一条逻辑流水线。`Switch` 通过必选参数 `pipe0` 和可选参数 `pipe1`、`pipe2`、`pipe3` 接收这些实例。`Switch(pipe) main;` 将名为 `pipe` 的实例传给 `pipe0`。接口见 [`tofino1_arch.p4`](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/backends/tofino/bf-p4c/p4include/tofino1_arch.p4)。

部署配置通过 `p4_pipeline_name` 引用 `Pipeline` 实例名，用 `pipe_scope` 列出该实例要部署到的设备逻辑 pipe 编号。物理 pipe 数量及端口映射取决于芯片型号和设备配置。例如，`pipeline_profile_a` 可部署到 pipe 0 和 2，`pipeline_profile_b` 可部署到 pipe 1 和 3。见 [Open P4Studio 的多 pipe 配置](https://github.com/p4lang/open-p4studio/blob/36838d82a59b0334d9368d6401c4ed6bd5fee214/pkgsrc/p4-examples/tofino/multipipe_custom_bfrt.conf.in)。

对于支持 `EntryScope` 属性的表，控制平面可通过 BF Runtime 设置表项在该实例覆盖的哪些 pipe 上共用。接口见 [BF Runtime 表属性](https://github.com/p4lang/open-p4studio/blob/36838d82a59b0334d9368d6401c4ed6bd5fee214/pkgsrc/bf-drivers/include/bf_rt/bf_rt_table_attributes.h)。

TNA 的 intrinsic metadata 提供端口、解析状态和流量管理等信息。要把用户元数据从 ingress 传到 egress，可以用内部报头携带所需字段，由 Ingress Deparser 写出，再由 Egress Parser 提取。Egress Deparser 在生成端口输出的报文时省去这个内部报头。见 Open P4Studio 的 [`tna_bridged_md` 示例](https://github.com/p4lang/open-p4studio/blob/36838d82a59b0334d9368d6401c4ed6bd5fee214/pkgsrc/p4-examples/p4_16_programs/tna_bridged_md/tna_bridged_md.p4)。

### 16.4.2 状态操作与硬件约束

`Register<T, I>` 定义按索引访问的状态数组，`T` 是单元类型，`I` 是索引类型。`RegisterAction<T, I, U>` 绑定一个寄存器。在 `apply` 中通过 `inout` 参数读取和更新单元，通过 `out` 参数给出 `execute(index)` 的返回值，类型为 `U`。接口见 [`tofino1_base.p4`](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/backends/tofino/bf-p4c/p4include/tofino1_base.p4#L633-L725)。

下面的代码在 ingress control 中声明 1024 个初值为 0 的计数单元。用 0~1023 的 `bit<32>` 索引调用 `increment.execute(index)`，指定单元加 1，调用者得到递增前的值。

```p4
Register<bit<32>, bit<32>>(1024, 0) counts;
RegisterAction<bit<32>, bit<32>, bit<32>>(counts) increment = {
    void apply(inout bit<32> value, out bit<32> previous) {
        previous = value;
        value = value + 1;
    }
};
```

一次 `execute` 把指定单元的读取、计算和写回合在一次原子操作中。分开调用 `read` 和 `write` 时，单次 extern 调用的原子性只覆盖各自的操作。见[第 12.6.2 节](12-外部对象Extern.md#1262-原子性与-bmv2-的实现边界)。

`apply` 中的计算需要映射到目标状态 ALU 的指令和操作数。Tofino 1 和 Tofino 2 每个寄存器最多绑定四个 `RegisterAction`，这个上限由 Tofino 后端检查。见 [p4c 的寄存器动作检查](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/backends/tofino/bf-p4c/midend/register_read_write.cpp#L43-L81)。

目标编译还会检查流水级和其他硬件资源。诊断和资源报告中常见的限制有以下几类。

- **流水线依赖**。有数据依赖的操作需要按可实现的顺序放置。一张表可能分布在多个流水级，多张表也可能共享一个流水级。
- **查找与存储资源**。匹配键宽度、表项数、SRAM/TCAM 和动作数据都会影响表的放置。
- **报文字段资源**。报文头向量（PHV）的空间及各流水级的访问能力会影响字段分配。
- **解析与反解析能力**。解析深度、提取方式和输出格式受目标限制。

### 16.4.3 公开工具链与硬件部署

**目标编译。** p4c 构建时启用 `ENABLE_TOFINO`，即可用 Tofino 后端编译 TNA/T2NA 程序。Open P4Studio 构建编译器子模块时会启用此选项。SDK 的 P4 构建流程会生成部署用的 `.conf` 文件，记录目标二进制、资源映射文件 `context.json` 和 BF Runtime 对象描述 `bf-rt.json` 的路径。见[编译器构建配置](https://github.com/p4lang/open-p4studio/blob/36838d82a59b0334d9368d6401c4ed6bd5fee214/pkgsrc/p4-compilers/CMakeLists.txt)和 [P4 程序编译说明](https://github.com/p4lang/open-p4studio/blob/36838d82a59b0334d9368d6401c4ed6bd5fee214/docs/P4-Compilation.md)。

**模型测试。** Open P4Studio 提供 Tofino 1/2 模型、用户态驱动和 PTF 测试。`run_tofino_model.sh` 启动模型，`run_switchd.sh` 按同一份 `.conf` 加载程序，`run_p4_tests.sh` 运行测试。配套示例使用 BF Runtime 配置表项等对象，并通过虚拟网卡收发测试报文。公开的 `bf-drivers` 构建依赖 x86-64 预编译库。见[模型运行步骤](https://github.com/p4lang/open-p4studio/blob/36838d82a59b0334d9368d6401c4ed6bd5fee214/README.md#run-the-tofino-model)和[预编译库说明](https://github.com/p4lang/open-p4studio/blob/36838d82a59b0334d9368d6401c4ed6bd5fee214/docs/processor-specific-binary-files.md)。

**实机部署。** 还需要与板卡和 SDE 匹配的板级支持包（BSP）、适配 ASIC 的 SerDes 驱动等组件。Intel 自 2026 年 1 月 1 日起停止批准 BSP 和硬件驱动的新访问申请。已有配套组件的用户可按上游说明适配驱动。见 [Open P4Studio 项目说明](https://github.com/p4lang/open-p4studio/blob/36838d82a59b0334d9368d6401c4ed6bd5fee214/README.md#what-is-included)和[实机驱动适配步骤](https://github.com/p4lang/open-p4studio/blob/36838d82a59b0334d9368d6401c4ed6bd5fee214/hw/RDC_README)。

## 16.5 PNA：面向 NIC 的架构

PNA（Portable NIC Architecture）描述网卡如何处理网络端口与主机虚拟端口（vport）之间的报文。0.7 版工作草案中的 `PNA_NIC` 装配 `MainParser → MainControl → MainDeparser`，来自网络和主机的报文共用这条流水线。

`input_port` 记录报文的来源端口，可用 `is_net_port` 或 `is_host_port` 判断端口类型。`MainControl` 调用 `send_to_port` 选择网络端口或主机 vport。主机消息处理负责在主机内存中的消息和网络报文之间转换，其 P4 接口留待后续定义。

**BMv2。** 使用 `<bmv2/pna.p4>` 编译的程序可在 `pna_nic` 中按 `input_port` 选择输出端口。实测 `p4c-bm2-pna` 不支持 `is_net_port` 和 `is_host_port`。调用 `drop_packet()` 可生成 JSON，`pna_nic` 加载时会报未知原语。见 [BMv2 PNA 接口](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/p4include/bmv2/pna.p4)和 [`pna_nic` 的转发原语](https://github.com/p4lang/behavioral-model/blob/2bdd0b7b2b2ae89faf2720f2158e9842bc6d2dd2/targets/pna_nic/primitives.cpp#L73-L80)。

**DPDK。** `p4c-dpdk --arch pna` 配套的 `<dpdk/pna.p4>` 仍要求为 `PNA_NIC` 传入 `PreControl`。程序读取方向元数据时，生成的指令按输入端口从 `direction` 寄存器取值，初值 `0` 表示 `NET_TO_HOST`。实测生成的 `.spec` 可在 DPDK SWX 中转发和丢弃报文。把端口对应的寄存器项设为 `1` 后，该端口的报文进入 `HOST_TO_NET` 分支。见 [DPDK PNA 接口](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/p4include/dpdk/pna.p4)和[方向元数据的转换](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/backends/dpdk/dpdkMetadata.cpp#L39-L95)。

## 16.6 从 V1Model 迁移到 PSA

### 16.6.1 按报文行为迁移

迁移时可以保留协议头定义和与目标无关的匹配逻辑，再逐项处理架构差异。

1. 确定 Ingress Deparser 输出的字节格式，以及 Egress Parser 需要重新提取的字段。
2. 为普通、克隆、resubmit、recirculate 路径分别确定元数据的产生点与使用点，并为循环路径设置终止条件。
3. 改写端口选择、丢弃、多播、解析错误和校验和处理，检查字段初值与类型转换。
4. 替换 extern 的构造、方法和调用位置，并核对初值、索引范围与原子性。
5. 调整控制平面对象、端口映射、PRE 配置和目标启动方式，按新生成的接口描述查找对象 ID。
6. 用同一组报文检查两个版本的出端口、报文内容和丢弃结果，再对新架构特有路径补充测试。

### 16.6.2 一个完整的双端口示例

两个版本都在端口 1、2 之间双向转发，解析不出完整以太网头或来自其他端口的报文均丢弃。转发时保留以太网头和未解析负载。

在仓库根目录运行下面的命令，创建实验目录。

```bash
mkdir -p build/ch16
```

将 V1Model 版本保存为 `build/ch16/v1model_pair.p4`。Ingress 通过 `egress_spec` 指定出端口，其他情况调用 `mark_to_drop`。

```p4
#include <core.p4>
#include <v1model.p4>

header ethernet_t {
    bit<48> dst;
    bit<48> src;
    bit<16> ether_type;
}
struct headers_t { ethernet_t ethernet; }
struct empty_t { }

parser ParserImpl(packet_in packet, out headers_t hdr, inout empty_t meta,
                  inout standard_metadata_t sm) {
    state start {
        packet.extract(hdr.ethernet);
        transition accept;
    }
}

control VerifyChecksumImpl(inout headers_t hdr, inout empty_t meta) {
    apply { }
}

control IngressImpl(inout headers_t hdr, inout empty_t meta,
                    inout standard_metadata_t sm) {
    apply {
        if (sm.parser_error != error.NoError || !hdr.ethernet.isValid()) {
            mark_to_drop(sm);
        } else if (sm.ingress_port == 1) {
            sm.egress_spec = 2;
        } else if (sm.ingress_port == 2) {
            sm.egress_spec = 1;
        } else {
            mark_to_drop(sm);
        }
    }
}

control EgressImpl(inout headers_t hdr, inout empty_t meta,
                   inout standard_metadata_t sm) {
    apply { }
}

control ComputeChecksumImpl(inout headers_t hdr, inout empty_t meta) {
    apply { }
}

control DeparserImpl(packet_out packet, in headers_t hdr) {
    apply { packet.emit(hdr.ethernet); }
}

V1Switch(ParserImpl(), VerifyChecksumImpl(), IngressImpl(), EgressImpl(),
         ComputeChecksumImpl(), DeparserImpl()) main;
```

将 PSA 版本保存为 `build/ch16/psa_pair.p4`。它使用 BMv2 的 `<bmv2/psa.p4>`。Ingress 通过 `send_to_port` 选择出端口，其他情况保留默认的丢弃决定。

```p4
#include <core.p4>
#include <bmv2/psa.p4>

header ethernet_t {
    bit<48> dst;
    bit<48> src;
    bit<16> ether_type;
}
struct headers_t { ethernet_t ethernet; }
struct empty_t { }

parser IngressParserImpl(packet_in packet, out headers_t hdr,
                        inout empty_t meta,
                        in psa_ingress_parser_input_metadata_t istd,
                        in empty_t resubmit_meta,
                        in empty_t recirculate_meta) {
    state start {
        packet.extract(hdr.ethernet);
        transition accept;
    }
}

control IngressImpl(inout headers_t hdr, inout empty_t meta,
                    in psa_ingress_input_metadata_t istd,
                    inout psa_ingress_output_metadata_t ostd) {
    apply {
        if (istd.parser_error == error.NoError && hdr.ethernet.isValid()) {
            if (istd.ingress_port == (PortId_t) 1) {
                send_to_port(ostd, (PortId_t) 2);
            } else if (istd.ingress_port == (PortId_t) 2) {
                send_to_port(ostd, (PortId_t) 1);
            }
        }
    }
}

control IngressDeparserImpl(packet_out packet,
                          out empty_t clone_i2e_meta,
                          out empty_t resubmit_meta,
                          out empty_t normal_meta,
                          inout headers_t hdr, in empty_t meta,
                          in psa_ingress_output_metadata_t istd) {
    apply { packet.emit(hdr.ethernet); }
}

parser EgressParserImpl(packet_in packet, out headers_t hdr,
                       inout empty_t meta,
                       in psa_egress_parser_input_metadata_t istd,
                       in empty_t normal_meta,
                       in empty_t clone_i2e_meta,
                       in empty_t clone_e2e_meta) {
    state start {
        packet.extract(hdr.ethernet);
        transition accept;
    }
}

control EgressImpl(inout headers_t hdr, inout empty_t meta,
                   in psa_egress_input_metadata_t istd,
                   inout psa_egress_output_metadata_t ostd) {
    apply {
        if (istd.parser_error != error.NoError || !hdr.ethernet.isValid()) {
            egress_drop(ostd);
        }
    }
}

control EgressDeparserImpl(packet_out packet,
                         out empty_t clone_e2e_meta,
                         out empty_t recirculate_meta,
                         inout headers_t hdr, in empty_t meta,
                         in psa_egress_output_metadata_t istd,
                         in psa_egress_deparser_input_metadata_t edstd) {
    apply { packet.emit(hdr.ethernet); }
}

IngressPipeline(IngressParserImpl(), IngressImpl(), IngressDeparserImpl()) ip;
EgressPipeline(EgressParserImpl(), EgressImpl(), EgressDeparserImpl()) ep;
PSA_Switch(ip, PacketReplicationEngine(), ep, BufferingQueueingEngine()) main;
```

PSA 的 Ingress Deparser 输出以太网头后，目标接上未解析负载。Egress Parser 从重组后的字节流重新提取以太网头，Egress Deparser 再将它写出。

检查工具是否齐全并编译两个版本：

```bash
command -v p4c-bm2-ss simple_switch p4c-bm2-psa psa_switch
p4c-bm2-ss --std p4-16 --Werror --Wdisable=unused \
  -o build/ch16/v1model_pair.json build/ch16/v1model_pair.p4
p4c-bm2-psa --std p4-16 --Werror --Wdisable=unused \
  -o build/ch16/psa_pair.json build/ch16/psa_pair.p4
build/p4-tools/bin/python -c 'import scapy'
```

`--Wdisable=unused` 用于忽略架构文件中本例用不到的声明。虚拟环境按[第 1 章](01-环境搭建.md#133-python-解释器与依赖)准备。BMv2 构建时需启用 `psa_switch` 目标。

### 16.6.3 用 PCAP 验证转发与丢弃

将以下脚本保存为 `build/ch16/verify_pair.py`。两个交换机读取同一组输入 PCAP，各自保存输出 PCAP 和日志。实验通过文件接口收发，可用普通用户运行。

```python
import subprocess
from contextlib import closing
from pathlib import Path
from shutil import copyfile
from tempfile import mkdtemp

from scapy.utils import PcapWriter, RawPcapReader

root = Path(__file__).resolve().parent
run_dir = Path(mkdtemp(prefix="pair-", dir=root))


def frame(port, length):
    header = bytes.fromhex("02000000000202000000000188b5")
    return header + bytes([port]) * (length - len(header))


def packets(path):
    if path.stat().st_size == 0:
        return []
    with closing(RawPcapReader(str(path))) as reader:
        return [data for data, _ in reader]


def verify(switch, program):
    work = run_dir / switch
    work.mkdir()
    for port in inputs:
        name = f"p{port}_in.pcap"
        copyfile(run_dir / name, work / name)

    command = [switch, "--use-files", "0", "--thrift-port", "0",
               "--log-console", "--log-level", "debug",
               "--notifications-addr", "ipc://notifications.ipc",
               "-i", "1@p1", "-i", "2@p2", "-i", "3@p3",
               str(root / program)]
    log_path = work / "switch.log"
    with log_path.open("w") as log:
        try:
            result = subprocess.run(command, cwd=work, stdout=log,
                                    stderr=subprocess.STDOUT, timeout=5)
        except subprocess.TimeoutExpired:
            pass
        else:
            raise RuntimeError(f"{switch} 提前退出（状态 {result.returncode}），见 {log_path}")

    assert packets(work / "p1_out.pcap") == valid[2], f"{switch} 端口 2 → 1 不一致"
    assert packets(work / "p2_out.pcap") == valid[1], f"{switch} 端口 1 → 2 不一致"
    assert packets(work / "p3_out.pcap") == [], f"{switch} 端口 3 出现输出"
    drops = log_path.read_text().count("Dropping packet at the end of ingress")
    assert drops == 3, f"{switch} 在 ingress 丢弃了 {drops} 帧，预期 3 帧"


valid = {port: [frame(port, n) for n in (14, 60, 128, 1514)] for port in (1, 2)}
short = b"\x00" * 13
inputs = {1: valid[1] + [short], 2: valid[2] + [short], 3: [frame(3, 60)]}
for port, frames in inputs.items():
    with PcapWriter(str(run_dir / f"p{port}_in.pcap"), linktype=1) as writer:
        writer.write(frames)

print(f"本次实验目录 {run_dir}")
verify("simple_switch", "v1model_pair.json")
verify("psa_switch", "psa_pair.json")
print("PASS 两个版本均转发 8 帧且逐字节一致，3 帧按预期丢弃")
```

```bash
build/p4-tools/bin/python build/ch16/verify_pair.py
```

端口 1、2 各收到 4 帧带完整以太网头的报文（14、60、128、1514 字节，不含 FCS）和一帧 13 字节短报文。14 字节恰好填满以太网头，13 字节会触发提取失败。端口 3 另收到一帧 60 字节的报文。每个版本应转发 8 帧，并在 ingress 丢弃两帧短报文和端口 3 的报文。

交换机读完输入后仍驻留。脚本等待 5 秒后回收子进程，再核对端口 1、2 的帧内容和顺序、端口 3 的空输出以及日志中的丢包数。运行失败时查看本次实验目录下对应交换机的 `switch.log`。

## 16.7 按目标与工具链选型

| 需求 | 可考察的架构或工具 | 先核对的条件 |
| ---- | ---- | ---- |
| 复现本教程的软件实验 | V1Model + BMv2                 | 编译器、目标程序、控制平面与测试版本匹配 |
| 研究可移植交换机程序 | PSA 及具体实现 | 所需路径、extern、资源容量与控制平面支持 |
| 为已有 Tofino 设备开发 | 对应版本的 TNA / T2NA 与 SDK | 芯片型号、编译映射、BSP、驱动和设备配置 |
| 可编程 NIC 实验 | PNA 或设备专用架构 | 型号是否开放所需的 P4 编译和部署接口 |
| Linux 内核报文处理 | `p4c-ebpf` 的 filter 模型或 PSA | TC/XDP 钩子、内核能力与加载工具 |
| DPDK 用户态处理 | `p4c-dpdk --arch psa` 或 `--arch pna` | 可加载 `.spec` 的 SWX 运行环境 |

**eBPF。** `p4c-ebpf --arch filter` 接受 `ebpf_model.p4` 和 `xdp_model.p4`。前者用于分类并决定放行或丢弃，后者还能通过 Deparser 改写报文。`p4c-ebpf --arch psa` 默认生成以 TC 为主的流水线，加 `--xdp` 可将主要处理移到 XDP。上游文档列出的 XDP 路径限制包括 recirculate、QoS 和 `CLONE_E2E`。生成的 C 代码还需编译成 BPF 对象，再交给内核校验和加载。见 [filter 模型](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/backends/ebpf/README.md#target-architectures)和 [PSA/eBPF 实现](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/backends/ebpf/psa/README.md#design)。

**DPDK。** PSA 和 PNA 程序都可生成 SWX 的 `.spec` 文件。PSA 默认只转换 Ingress 流水线。对照实验中，带 Egress 改写的程序可以编译，但默认生成的 `.spec` 未包含这项改写，SWX 输出的报文也保留原字段。PNA 的包接口和方向元数据见 [16.5 节](#165-pna面向-nic-的架构)。后端限制见 [DPDK 后端说明](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/backends/dpdk/README.md#dpdk-target-limitations)。

`p4c --target-help` 列出通用驱动注册的目标与架构组合。使用 PSA/eBPF 或 PNA/DPDK 时，可直接调用上面的后端命令选择架构。

本教程保留 V1Model 作为主要实验架构。需要迁移时，除改写接口外，还应验证报文内容、状态访问、控制平面和资源使用是否符合目标要求。

## 16.8 资源指引

- 编写 `psa_switch` 程序时，对照目标提供的类型和声明。见 [BMv2 的 `psa.p4`](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/p4include/bmv2/psa.p4)。
- 查找 TNA/T2NA 架构头文件、资源映射代码和部署资料，见 [p4c 的 Tofino 后端](https://github.com/p4lang/p4c/tree/8b6de3c579e717ee278c38041b868e9ef2345f5f/backends/tofino)和 [Open P4Studio 项目说明](https://github.com/p4lang/open-p4studio/blob/36838d82a59b0334d9368d6401c4ed6bd5fee214/README.md)。
- 查阅 Linux 内核或 DPDK 软件流水线的运行方式与功能限制，见 [PSA/eBPF 实现](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/backends/ebpf/psa/README.md)和 [DPDK 后端说明](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/backends/dpdk/README.md)。

## 16.9 本章小结

在 PSA 的普通路径中，Egress Parser 会重新解析 Ingress Deparser 输出的报文。Ingress 默认丢弃，普通转发和克隆等路径各有元数据。迁移 V1Model 程序时，先核对两版的出端口选择与丢弃条件，再用同一组 PCAP 比较输出。见[双端口对照实验](#1663-用-pcap-验证转发与丢弃)。

TNA 在部署配置中把逻辑流水线映射到设备的 pipe，表的放置和状态操作受硬件资源限制。PNA 的网络侧与主机侧共用一条报文流水线，编译时要选用目标配套的架构头文件。

## 16.10 学完之后

可从二层转发实验继续练习迁移。先记录已知单播和未知目的地址泛洪的出端口与副本数，再用相同输入核对迁移后的结果。实验入口见 [02-l2-switch](../examples/02-l2-switch/README.md)，其他实验见[示例目录](../examples/README.md#选择一个实验)。

- 回顾跨架构共用的报文输入和输出接口，见[附录 A · 核心库 `core.p4` 解析](../appendix/A-核心库core.p4解析.md)。
- 查找中英术语、常用写法和编译命令，见[附录 B · 术语表](../appendix/B-术语表.md)和[附录 E · 语法与编译速查](../appendix/E-语法与编译速查.md)。
- 查找规范、项目和参考资料，见[附录 C · 学习资源清单](../appendix/C-学习资源.md)。
- 按报错或运行现象排查工具链与实验环境，见[附录 D · 常见问题与调试技巧](../appendix/D-常见问题.md)。
