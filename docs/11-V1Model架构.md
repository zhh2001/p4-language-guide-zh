# 11 · V1Model 架构详解

本章说明 V1Model 的处理块接口、标准元数据及特殊报文路径。接口与目标行为分别见 [p4c 的 `v1model.p4`](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/p4include/v1model.p4) 和 [BMv2 `simple_switch` 文档](https://github.com/p4lang/behavioral-model/blob/2bdd0b7b2b2ae89faf2720f2158e9842bc6d2dd2/docs/simple_switch.md)。

下文摘录的接口声明用于对照参数，程序通过 `#include <v1model.p4>` 引入这些定义。涉及 `hdr`、`meta`、`sm` 的片段采用 11.7 节的命名，额外类型会在相应位置说明。

## 11.1 V1Model 概览

V1Model 是 BMv2 `simple_switch` 使用的架构。普通单播报文的处理顺序可概括为：

```mermaid
flowchart TB
    P[Parser] --> V[VerifyChecksum]
    V --> I[Ingress]
    I --> Q[复制与排队]
    Q --> E[Egress]
    E --> C[ComputeChecksum]
    C --> D[Deparser]
    D --> O[端口输出]
```

图中展示普通单播的转发路径。解析和校验和检查的结果通过错误状态传给 Ingress，由程序决定继续处理还是丢弃。原报文在 Ingress 被丢弃后不再进入 Egress，克隆、重提交、重循环等请求的处理顺序见 11.5 节。

| 可编程块        | 主要职责                                 |
| --------------- | ---------------------------------------- |
| Parser          | 提取报头、产生解析错误                   |
| VerifyChecksum  | 验证指定数据的校验和                     |
| Ingress         | 查表、修改报头、选择单播或多播等处理方式 |
| Egress          | 按已选定的出端口和报文副本执行处理       |
| ComputeChecksum | 更新输出所需的校验和                     |
| Deparser        | 按程序顺序输出有效报头                   |

复制、排队和调度由目标实现。P4 程序通过元数据选择相应行为，控制平面则配置复制规则、队列深度和速率。

## 11.2 顶层 Package

`V1Switch` 接收六个处理块：

```p4
package V1Switch<H, M>(Parser<H, M> p,
                      VerifyChecksum<H, M> vr,
                      Ingress<H, M> ig,
                      Egress<H, M> eg,
                      ComputeChecksum<H, M> ck,
                      Deparser<H> dep);
```

它们都没有默认值或 `@optional` 标记，装配时必须全部提供：

```p4
V1Switch(MyParser(), MyVerifyChecksum(), MyIngress(), MyEgress(),
         MyComputeChecksum(), MyDeparser()) main;
```

不需要某个 Control 执行操作时，可以提供接口匹配、`apply` 为空的实现。构造调用在编译期完成装配，运行时由目标按架构规定调用各处理块，见 [第 10 章](./10-架构与包.md)。

## 11.3 六个块的接口

### 11.3.1 Parser

```p4
parser Parser<H, M>(packet_in packet, out H hdr,
                    inout M meta, inout standard_metadata_t sm);
```

`packet` 提供输入字节，`hdr` 接收解析得到的报头。报头的初始有效性、字段初始化和提取规则见 [第 6 章](./06-Parser解析器.md)。

用户元数据 `meta` 与标准元数据 `sm` 都是 `inout` 参数。重提交和重循环保留的用户元数据也通过 `meta` 传入，初始化时应区分首次处理与再次处理，保留后续仍要使用的值。

### 11.3.2 VerifyChecksum

```p4
control VerifyChecksum<H, M>(inout H hdr, inout M meta);
```

这里调用 `verify_checksum` 或 `verify_checksum_with_payload`。验证失败时，目标将错误记录在 `sm.checksum_error`，由 Ingress 读取并决定如何处理。该块本身没有独立的标准元数据参数。

### 11.3.3 Ingress

```p4
control Ingress<H, M>(inout H hdr, inout M meta,
                      inout standard_metadata_t sm);
```

Ingress 通常先检查解析和校验和结果，再查表并选择去向。普通单播使用 `sm.egress_spec`，多播使用 `sm.mcast_grp`。本机 `simple_switch` 在普通入站路径中将 `egress_spec` 初始化为 0，程序应明确选择出端口，或调用 `mark_to_drop` 标记丢弃。

### 11.3.4 Egress

```p4
control Egress<H, M>(inout H hdr, inout M meta,
                     inout standard_metadata_t sm);
```

报文入队时，`simple_switch` 就已确定出端口。进入 Egress 时，目标把该端口写入 `sm.egress_port`，并把 `sm.egress_spec` 重置为非丢包值。多播和克隆产生的副本分别执行 Egress，可按 `egress_port` 改写报头或丢弃副本。[BMv2 的 Egress 初始化](https://github.com/p4lang/behavioral-model/blob/1.15.8/targets/simple_switch/simple_switch.cpp#L684-L689)

Egress 结束时，`egress_spec` 等于丢包值会使当前副本被丢弃。需要发送的副本沿用入队时确定的端口。用默认设置运行 11.7 节的示例时，在 `MyEgress` 中写入 `sm.egress_spec = 1;`，报文仍从端口 2 输出。`egress_port` 应作为只读字段使用，赋值只会改变程序随后读到的值。

### 11.3.5 ComputeChecksum

```p4
control ComputeChecksum<H, M>(inout H hdr, inout M meta);
```

这里调用 `update_checksum` 或 `update_checksum_with_payload`。它位于 Egress 之后、报头输出之前，因而能覆盖 Egress 对参与计算字段的修改。函数的第一个参数控制是否计算，该块的语句限制见 11.8 节。

### 11.3.6 Deparser

```p4
control Deparser<H>(packet_out packet, in H hdr);
```

`hdr` 为 `in` 参数，其字段和有效位均为只读。BMv2 在编译期确定输出顺序，运行时按有效位输出并保留未解析负载。支持的语句和调用形式见 [9.7 节](./09-Deparser反解析器.md#97-deparser-中能写哪些逻辑)。

接口没有独立的用户元数据参数。需要把元数据传入报文时，应在前面的处理块中将选定值写入有效且已初始化的报头，再输出该报头，见 [9.9 节](./09-Deparser反解析器.md#99-哪些数据会出现在输出中)。

## 11.4 `standard_metadata_t` 速查

以下为本机头文件提供的字段。表中的“只读”是架构对字段的使用约定，程序应按此约定访问。整个结构体的参数方向仍是 `inout`，字段的访问规则还需结合其含义和有效阶段判断。

| 字段                       | 类型/位宽 | 含义与使用位置                                         |
| -------------------------- | --------- | ------------------------------------------------------ |
| `ingress_port`             | `bit<9>`  | 普通入站报文的入端口，只读，特殊路径中的值见 11.8 节   |
| `egress_spec`              | `bit<9>`  | Ingress 选择单播出端口，两阶段均参与丢弃判断           |
| `egress_port`              | `bit<9>`  | 本次 Egress 的出端口，只读，由目标在 Egress 开始前设置 |
| `instance_type`            | `bit<32>` | 当前处理阶段的实例类型，只读，见 11.6 节               |
| `packet_length`            | `bit<32>` | 当前报文实例的长度，单位为字节，只读                   |
| `enq_timestamp`            | `bit<32>` | 入队时间戳，Egress 读取                                |
| `enq_qdepth`               | `bit<19>` | 入队时的队列深度，单位为报文数，Egress 读取            |
| `deq_timedelta`            | `bit<32>` | 排队时间，Egress 读取                                  |
| `deq_qdepth`               | `bit<19>` | 出队时的队列深度，单位为报文数，Egress 读取            |
| `ingress_global_timestamp` | `bit<48>` | 入站时间戳，只读                                       |
| `egress_global_timestamp`  | `bit<48>` | 开始 Egress 处理的时间戳，Egress 读取                  |
| `mcast_grp`                | `bit<16>` | Ingress 指定多播组，0 表示不请求多播                   |
| `egress_rid`               | `bit<16>` | 多播复制节点的 replication ID，Egress 读取             |
| `checksum_error`           | `bit<1>`  | 校验和验证失败时为 1，Ingress 读取                     |
| `parser_error`             | `error`   | Parser 的错误结果，无错误时为 `error.NoError`          |
| `priority`                 | `bit<3>`  | 入队时选择优先级队列                                   |

队列和时间戳字段通过头文件中的 `@alias` 对应到 BMv2 内部字段，程序通过 `v1model.p4` 使用这组映射。

本机头文件默认使用 `V1MODEL_VERSION=20180101`。设置为 `20200408` 或更大值时，三个端口字段改用 `PortId_t`，它在本机定义中是 `bit<9>` 的别名。版本宏还会影响部分 extern 接口，相关声明需与头文件版本配套使用。

### 11.4.1 长度、时间戳与队列

普通入站报文的 `packet_length` 记录交给 BMv2 的报文字节数，是否包含 Ethernet FCS 由收发路径决定。最终输出长度还取决于报头的有效性和 Deparser 的输出，修改报头或协议长度字段时，需将输入长度与实际输出字节数分开核对。

BMv2 的入站、入队和 Egress 时间戳以交换机启动为起点，单位为微秒。`deq_timedelta` 是从入队到出队的用时，单位同样为微秒。时间字段按各自的位宽回绕。

`enq_qdepth` 统计本报文入队前队列中已有的报文数，`deq_qdepth` 统计本报文出队后队列中剩余的报文数。两者都只统计该出端口上本报文所在的优先级队列，在 Egress 读取。队列满时，新报文会在入队时被丢弃。

`simple_switch` 默认每个出端口只有优先级 0 的队列。启动时在 JSON 参数后加 `-- --priority-queues 3`，可使用优先级 0、1、2。Ingress 写入 `sm.priority` 选择队列，超出范围的报文会在入队时被丢弃。报文进入 Egress 时已经出队，此时改写 `priority` 只会改变元数据的值。

同一出端口有多个队列可出队时，先从数值较高的优先级队列取包。较高优先级的队列等待限速放行时，已就绪的低优先级队列仍可出队。[BMv2 的队列调度](https://github.com/p4lang/behavioral-model/blob/1.15.8/include/bm/bm_sim/queueing.h#L552-L582)

在 `simple_switch_CLI` 中，可以把端口 2 的优先级 0 队列容量设为 3 帧，出队速率限制为 10 帧/秒。

```text
set_queue_depth 3 2 0
set_queue_rate 10 2 0
```

先发一帧并等它出队，再迅速向同一队列发三帧。后三帧的 `enq_qdepth` 依次为 `0`、`1`、`2`，`deq_qdepth` 依次为 `2`、`1`、`0`，出队间隔约为 100,000 微秒。可在 Egress 将这些字段写入报头，再从输出帧读取，见 [9.9 节](./09-Deparser反解析器.md#99-哪些数据会出现在输出中)。

### 11.4.2 出端口、多播与丢弃

丢包值默认为 511。若要改为 7，可以在 `simple_switch` 启动命令的 JSON 参数后加 `-- --drop-port 7`。P4 程序调用 `mark_to_drop(sm)` 即可使用交换机当前的丢包值。

`mcast_grp` 为非零值时，目标查找控制平面配置的多播组，按组内复制节点产生副本。没有有效复制节点时，不产生输出。`egress_rid` 取自复制节点的 RID 配置，同一个节点发往多个端口时，这些副本使用相同的 RID。

## 11.5 常用 extern 函数

### 11.5.1 `mark_to_drop`

```p4
extern void mark_to_drop(inout standard_metadata_t standard_metadata);
```

该调用将 `egress_spec` 设为目标的丢包值，并清零 `mcast_grp`，随后继续执行代码。后续语句可改写这两个字段，改变报文的去向。

要在标记丢弃后结束当前控制调用链，可执行 `exit`，见 [7.7 节](./07-控制块与动作.md#77-noaction-与-mark_to_drop)。

与克隆、重提交等请求同时出现时，按 [11.5.8 节](#1158-多种请求同时出现时) 的顺序处理。

### 11.5.2 校验和验证与更新

两个接口的第三个参数方向不同：

```p4
extern void verify_checksum<T, O>(in bool condition, in T data,
                                  in O checksum, HashAlgorithm algo);
extern void update_checksum<T, O>(in bool condition, in T data,
                                  inout O checksum, HashAlgorithm algo);
```

`verify_checksum` 读取报头中已有的校验和值，通过架构错误状态报告结果。`update_checksum` 将计算结果写回。条件为 `false` 时，前者跳过本次验证并保留已有错误状态，后者保留输出字段的原值。

按接口约束，`data` 是由 `bit<W>`、`int<W>` 或 `varbit<W>` 字段组成的元组，总位宽须为校验和值位宽的整数倍，校验和字段为 `bit<X>`。算法参数须为编译期常量，算法与位宽的组合须符合目标支持范围。

IPv4 固定报头使用 `csum16`，参与计算的数据按报头顺序排列，并排除原 `hdrChecksum` 字段，完整代码见 11.7 节。带选项的 IPv4 报头见[第 9.7.1 节](./09-Deparser反解析器.md#971-校验和的处理位置)。

带 `_with_payload` 后缀的接口会再纳入 Parser 未解析的字节，其覆盖范围由 Parser 消耗的字节数决定。计算 TCP/UDP 校验和时，需要安排伪首部和传输层字段，并核对未解析部分是否包含协议长度以外的填充。

### 11.5.3 `hash`

```p4
extern void hash<O, T, D, M>(out O result, in HashAlgorithm algo,
                             in T base, in D data, in M max);
```

下面片段可放在 Ingress 的 `apply` 中，调用前应确保 Ethernet 报头有效：

```p4
bit<32> bucket;
hash(bucket, HashAlgorithm.crc32, 32w0,
     { hdr.ethernet.src, hdr.ethernet.dst }, 32w8);
```

`base` 是起始桶号，`max` 是桶数。设 `H` 为算法对 `data` 的计算结果，`max > 0` 时桶号为 `base + H % max`。上例的桶号为 0~7，`base = 10`、`max = 3` 时则为 10~12。`base` 和 `max` 都可以在运行时给出。`max = 0` 时使用 `base`，BMv2 会记录警告。

BMv2 读取 `base` 和 `max` 的低 64 位，用 64 位无符号运算计算桶号，再按 `result` 的位宽写回。例如，`base = 250`、`max = 16` 时，余数为 13 就会得到桶号 263，写入 `bit<8>` 后只保留低 8 位，结果为 7。要保留完整桶范围，`base`、`max` 和最大桶号都须能用 64 位无符号整数表示，`result` 也须能容纳最大桶号。[BMv2 的哈希结果写回](https://github.com/p4lang/behavioral-model/blob/1.15.8/targets/simple_switch/primitives.cpp#L318-L335)

### 11.5.4 `random`

```p4
extern void random<T>(out T result, in T lo, in T hi);
```

`result`、`lo` 和 `hi` 使用同一个 `bit<W>` 类型，上下界可以在运行时给出。`lo <= hi` 时，结果取自包含两端点的区间 `[lo, hi]`。`lo == hi` 时，结果固定为该值。

V1Model 未规定 `lo > hi` 时的结果。BMv2 会记录警告并跳过原语的写回。调用前对 `out` 实参的赋值可能在编译时被消除。需要固定的兜底值时，先检查上下界，在反转分支直接给结果赋值。

BMv2 使用无符号 64 位整数比较上下界并生成结果。宽于 64 位的实参可通过编译，BMv2 只读取上下界的低 64 位，写入的采样结果也最多占 64 位。`bit<0>` 的上下界和结果都只能是 0。[BMv2 的随机数实现](https://github.com/p4lang/behavioral-model/blob/1.15.8/targets/simple_switch/primitives.cpp#L51-L77)

### 11.5.5 `clone` 与元数据保留

```p4
extern void clone(in CloneType type, in bit<32> session);
extern void clone_preserving_field_list(in CloneType type,
                                        in bit<32> session, bit<8> index);
```

`session` 是镜像会话标识，需由控制平面预先配置。例如，在已绑定端口 3 的实验中，向 `simple_switch_CLI` 输入以下命令，将会话 100 的副本发往端口 3：

```text
mirroring_add 100 3
```

P4 程序再在 Ingress 调用 `clone(CloneType.I2E, 100)`。镜像会话也可以通过 `mirroring_add_mc` 关联一个已用 `mc_*` 命令配置好的多播组。

| 操作            | 调用位置 | 副本起点与报头内容                                              |
| --------------- | -------- | --------------------------------------------------------------- |
| `CloneType.I2E` | Ingress  | 从本轮 Parser 的输入字节重新解析，随后直接进入 Egress           |
| `CloneType.E2E` | Egress   | 继承本轮 Egress 结束时的报头字段值和有效位，直接再次执行 Egress |

副本继续输出时，在自己的 Egress 之后执行校验和更新与反解析。

原报文继续按自己的路径处理，未配置镜像会话时不产生对应副本。同一次 Ingress 或 Egress 执行中多次调用克隆接口，以最后一次请求的会话和字段列表为准。

`clone` 使用空字段列表。`clone_preserving_field_list` 的 `index` 是编译期常量，选择用户元数据中带有 `@field_list(index)` 的字段。`@field_list(1, 2)` 将一个字段加入两个列表。下面的例子将原入端口加入列表 1。

```p4
struct metadata {
    @field_list(1)
    bit<9> original_port;
}
```

在 Ingress 中设置 `meta.original_port = sm.ingress_port`，再调用 `clone_preserving_field_list(CloneType.I2E, 100, 1)`。I2E 取 Ingress 结束时的字段值，E2E 取 Egress 结束时的字段值。

I2E 重解析时，Parser 通过 `sm.ingress_port` 读取原入端口。重解析结束后，BMv2 重置副本元数据，再写入保留字段和 `instance_type = 1`。在 Egress 使用这个类型值识别 I2E 副本，从保留的 `meta.original_port` 读取原入端口。[BMv2 的 I2E 重解析与字段复制](https://github.com/p4lang/behavioral-model/blob/1.15.8/targets/simple_switch/simple_switch.cpp#L565-L581)

E2E 副本在 Egress 的 `instance_type` 为 2。若只为普通报文请求 E2E 克隆，可在 Egress 中使用条件 `sm.instance_type == 0`。

### 11.5.6 `digest`

```p4
extern void digest<T>(in bit<32> receiver, in T data);
```

`digest` 在 Ingress 记录调用时的 `data`。BMv2 在该次 Ingress 结束时提交最后一次请求。调用后改写源 MAC 并标记丢弃，控制平面收到的摘要仍携带改写前的源 MAC。[BMv2 提交摘要的时机](https://github.com/p4lang/behavioral-model/blob/1.15.8/targets/simple_switch/simple_switch.cpp#L595-L605)

BMv2 忽略 `receiver` 的数值。用命名结构体作为 `T` 时，编译器将结构体名称用作 P4Info 中的摘要名称。MAC 学习示例见 [12.9 节](./12-外部对象Extern.md#129-digest向控制平面报告数据)。

`simple_switch` 通过通知套接字发送摘要批次，接收方通过 Thrift 确认。使用 P4Runtime 时，控制器用 `DigestEntry` 配置摘要，在 `StreamChannel` 接收 `DigestList` 并用 `DigestListAck` 确认。控制端流程见 [15.7 节](./15-P4Runtime控制平面.md#157-典型模式l2-学习)。

### 11.5.7 重提交与重循环

```p4
extern void resubmit_preserving_field_list(bit<8> index);
extern void recirculate_preserving_field_list(bit<8> index);
```

| 操作                                | 调用位置 | 再次进入 Parser 的字节                     | Parser/Ingress 的 `instance_type` |
| ----------------------------------- | -------- | ------------------------------------------ | --------------------------------- |
| `resubmit_preserving_field_list`    | Ingress  | 本轮 Parser 收到的报文字节                 | 6（`RESUBMIT`）                   |
| `recirculate_preserving_field_list` | Egress   | 本轮更新校验和、执行 Deparser 后的报文字节 | 4（`RECIRC`）                     |

重提交丢弃本轮 Ingress 对报头的修改。若报文已经重循环过，重提交恢复的是最近一次进入 Parser 时的字节。重循环则把本轮 Deparser 输出的有效报头和剩余负载交回 Parser。[BMv2 重提交路径](https://github.com/p4lang/behavioral-model/blob/1.15.8/targets/simple_switch/simple_switch.cpp#L600-L623) [BMv2 重循环路径](https://github.com/p4lang/behavioral-model/blob/1.15.8/targets/simple_switch/simple_switch.cpp#L744-L771)

`index` 是编译期确定的 `bit<8>` 值，选择用户元数据中带有对应 `@field_list` 标记的字段。两种调用都记录请求，分别保留 Ingress 或 Egress 结束时的字段值，其余用户元数据在再次解析前重置。同一次 Ingress 或 Egress 执行中多次调用时，只采用最后一次指定的索引。

两条路径都需要终止条件。例如，只对普通入站报文重提交一次，可在 Ingress 检查 `sm.instance_type == 0`。用字段列表保留重循环计数的写法见 [12.11 节](./12-外部对象Extern.md#1211-重提交与重循环)。

### 11.5.8 多种请求同时出现时

Ingress 结束时，`simple_switch` 先处理 I2E 克隆，再提交 `digest`。镜像副本和摘要的处理独立于原报文的去向。随后按下列顺序检查条件，由第一个满足的条件决定原报文的去向。

1. 已请求重提交，将原报文送回 Parser。
2. `mcast_grp` 为非零值，按多播组复制。没有有效复制节点时，这一步产生零个多播副本。
3. `egress_spec` 为丢包值，丢弃原报文。
4. 其余情况按 `egress_spec` 指定的端口入队。

判断使用 Ingress 结束时的字段值。例如，先调用 `mark_to_drop(sm)`，再写入有效的 `mcast_grp`，此时多播优先于丢弃。[BMv2 的 Ingress 后处理](https://github.com/p4lang/behavioral-model/blob/1.15.8/targets/simple_switch/simple_switch.cpp#L548-L646)

Egress 结束时先处理 E2E 克隆，再检查 `egress_spec`。为丢包值时直接丢弃当前报文，丢弃优先于重循环。其余报文更新校验和并执行 Deparser，有重循环请求时回到 Parser，否则从已选定的 `egress_port` 输出。各多播副本独立执行这一流程。[BMv2 的 Egress 后处理](https://github.com/p4lang/behavioral-model/blob/1.15.8/targets/simple_switch/simple_switch.cpp#L700-L774)

## 11.6 `instance_type` 的取值与阶段

下表对应本机 [`SimpleSwitch::PktInstanceType`](https://github.com/p4lang/behavioral-model/blob/2bdd0b7b2b2ae89faf2720f2158e9842bc6d2dd2/targets/simple_switch/simple_switch.h)：

| 值  | 名称            | 主要含义                                           |
| --- | --------------- | -------------------------------------------------- |
| 0   | `NORMAL`        | 从端口进入的普通报文，也用于普通单播的 Egress 处理 |
| 1   | `INGRESS_CLONE` | I2E 克隆副本进入 Egress                            |
| 2   | `EGRESS_CLONE`  | E2E 克隆副本进入 Egress                            |
| 3   | `COALESCED`     | 源码中定义的枚举值，本章所述路径不使用             |
| 4   | `RECIRC`        | 重循环报文再次进入 Parser/Ingress                  |
| 5   | `REPLICATION`   | Ingress 多播复制后的 Egress 副本                   |
| 6   | `RESUBMIT`      | 重提交报文再次进入 Parser/Ingress                  |

这些名称来自目标的 C++ 枚举。P4 程序需要比较实例类型时，应按表中的数值声明所用常量。

重提交或重循环后的报文若选择普通单播，BMv2 在入队前将 `instance_type` 设为 0。若 Egress 需要识别此前的处理路径，可在 Ingress 将类型写入用户元数据。[BMv2 的普通单播入队](https://github.com/p4lang/behavioral-model/blob/1.15.8/targets/simple_switch/simple_switch.cpp#L636-L646)

## 11.7 完整示例：固定 IPv4 路由实验

下面程序可保存为 `v1model-demo.p4`。它只接收无 VLAN、IHL 为 5 的 IPv4 报文，检查长度、解析错误、校验和和 TTL，再查一条固定路由：目的地址属于 `10.0.2.0/24` 时，从端口 2 输出，并改写两端 MAC、递减 TTL、更新 IPv4 校验和。

```p4
#include <core.p4>
#include <v1model.p4>

error { BadIPv4Version, UnsupportedIPv4Options, BadIPv4Length }

header ethernet_t {
    bit<48> dst;
    bit<48> src;
    bit<16> etherType;
}
header ipv4_t {
    bit<4> version;
    bit<4> ihl;
    bit<8> diffserv;
    bit<16> totalLen;
    bit<16> identification;
    bit<3> flags;
    bit<13> fragOffset;
    bit<8> ttl;
    bit<8> protocol;
    bit<16> hdrChecksum;
    bit<32> src;
    bit<32> dst;
}
struct headers {
    ethernet_t ethernet;
    ipv4_t ipv4;
}
struct metadata { }

parser MyParser(packet_in packet, out headers hdr,
                inout metadata meta, inout standard_metadata_t sm) {
    state start {
        packet.extract(hdr.ethernet);
        transition select(hdr.ethernet.etherType) {
            0x0800: parse_ipv4;
            default: accept;
        }
    }
    state parse_ipv4 {
        packet.extract(hdr.ipv4);
        verify(hdr.ipv4.version == 4, error.BadIPv4Version);
        verify(hdr.ipv4.ihl == 5, error.UnsupportedIPv4Options);
        verify(hdr.ipv4.totalLen >= 20, error.BadIPv4Length);
        verify((bit<32>)hdr.ipv4.totalLen <= sm.packet_length - 14,
               error.BadIPv4Length);
        transition accept;
    }
}
control MyVerifyChecksum(inout headers hdr, inout metadata meta) {
    apply {
        verify_checksum(
            hdr.ipv4.isValid() && hdr.ipv4.ihl == 5,
            { hdr.ipv4.version, hdr.ipv4.ihl, hdr.ipv4.diffserv,
              hdr.ipv4.totalLen, hdr.ipv4.identification,
              hdr.ipv4.flags, hdr.ipv4.fragOffset,
              hdr.ipv4.ttl, hdr.ipv4.protocol,
              hdr.ipv4.src, hdr.ipv4.dst },
            hdr.ipv4.hdrChecksum, HashAlgorithm.csum16);
    }
}
control MyIngress(inout headers hdr, inout metadata meta,
                  inout standard_metadata_t sm) {
    action drop() {
        mark_to_drop(sm);
    }
    action forward(bit<48> dst_mac, bit<48> src_mac, bit<9> port) {
        hdr.ethernet.dst = dst_mac;
        hdr.ethernet.src = src_mac;
        hdr.ipv4.ttl = hdr.ipv4.ttl - 1;
        sm.egress_spec = port;
    }
    table ipv4_lpm {
        key = { hdr.ipv4.dst: lpm; }
        actions = { forward; drop; }
        const default_action = drop();
        const entries = {
            0x0a000200 &&& 0xffffff00: forward(0x020000000202, 0x020000000201, 2);
        }
    }
    apply {
        if (sm.parser_error != error.NoError || sm.checksum_error == 1) {
            drop();
            exit;
        }
        if (!hdr.ipv4.isValid()) {
            drop();
            exit;
        }
        if (hdr.ipv4.ttl <= 1) {
            drop();
            exit;
        }
        ipv4_lpm.apply();
    }
}
control MyEgress(inout headers hdr, inout metadata meta,
                 inout standard_metadata_t sm) {
    apply { }
}
control MyComputeChecksum(inout headers hdr, inout metadata meta) {
    apply {
        update_checksum(
            hdr.ipv4.isValid() && hdr.ipv4.ihl == 5,
            { hdr.ipv4.version, hdr.ipv4.ihl, hdr.ipv4.diffserv,
              hdr.ipv4.totalLen, hdr.ipv4.identification,
              hdr.ipv4.flags, hdr.ipv4.fragOffset,
              hdr.ipv4.ttl, hdr.ipv4.protocol,
              hdr.ipv4.src, hdr.ipv4.dst },
            hdr.ipv4.hdrChecksum, HashAlgorithm.csum16);
    }
}
control MyDeparser(packet_out packet, in headers hdr) {
    apply {
        packet.emit(hdr.ethernet);
        packet.emit(hdr.ipv4);
    }
}

V1Switch(MyParser(), MyVerifyChecksum(), MyIngress(), MyEgress(),
         MyComputeChecksum(), MyDeparser()) main;
```

编译命令：

```bash
p4test --std p4-16 v1model-demo.p4
p4c-bm2-ss --std p4-16 --arch v1model -o v1model-demo.json v1model-demo.p4
```

绑定输入端口与端口 2 后即可测试，`const entries` 中的路由已随程序加载。P4 源码使用 `&&&` 掩码表达前缀，本例的 `0x0a000200 &&& 0xffffff00` 对应 `10.0.2.0/24`。

需要运行双向路由实验时，可使用仓库的 [IPv4 路由示例](../examples/03-ipv4-router/README.md)。其脚本编译示例目录中的 `router.p4`，再通过 Thrift 分别配置路由、下一跳 MAC 和出端口 MAC，命令及参数以该示例的 README 为准。

| 输入条件                                           | 预期结果                                     |
| -------------------------------------------------- | -------------------------------------------- |
| 有效报文、TTL 大于 1、命中固定前缀                 | 输出端口 2，TTL 减 1，MAC 与 IPv4 校验和更新 |
| Ethernet/IPv4 被截断，或 IPv4 版本、长度不符合检查 | 丢弃                                         |
| IPv4 校验和错误                                    | 丢弃                                         |
| TTL 为 0 或 1                                      | 丢弃                                         |
| 路由未命中、非 IPv4、VLAN 或 IPv4 选项             | 丢弃                                         |

示例使用静态 MAC 地址和固定路由，实验时应按拓扑配置端口。BMv2 保留未解析部分，实际输入中位于 IPv4 数据报之后的 Ethernet 填充也会随报文输出。

本机已逐字节验证正常转发、TTL 边界、错误校验和、截断、长度不一致、路由未命中及填充保留等情况。修改 TTL 不影响 TCP/UDP 伪首部，因此本例只需更新 IPv4 报头校验和。

## 11.8 架构与实现边界

| 项目                 | 应如何理解                                                                                           |
| -------------------- | ---------------------------------------------------------------------------------------------------- |
| 六个顶层块           | Package 接口固定，Ingress/Egress 内可组织子 Control 和多张表                                         |
| 校验和位宽           | 接口为 `bit<X>`，本机已验证 `bit<32>` 配合 `crc32`                                                   |
| 端口号               | 本机元数据为 9 位，可编码 0~511，可用输出端口取决于丢包值和接口绑定配置。本机文件端口 300 已验证可用 |
| Parser 长度接口      | 本机后端不支持 `packet_in.length()`，11.7 节使用普通入站路径的 `sm.packet_length`                    |
| 校验和与 Deparser 块 | 校验和块仅支持对应的校验和调用、块语句和 `return`，Deparser 的报头输出顺序在编译期确定               |
| 性能与资源           | BMv2 用于软件功能验证，迁移到硬件时另行核对流水线阶段、存储资源和吞吐量                              |

BMv2 重提交和重循环后，Parser 与 Ingress 读到的 `sm.ingress_port` 为 0。需要跨克隆、重提交或重循环保留原入端口时，在首次 Ingress 将它写入用户元数据，并用 `@field_list` 标记该字段。后续处理从该字段读取原入端口。

## 11.9 本章小结

使用 V1Model 时，要结合接口方向、元数据的有效阶段和报文路径安排处理逻辑。先处理解析与校验和错误，再安排转发和特殊请求。克隆、重提交和重循环的字节来源、元数据保留时机各有区别，实验时应同时核对实际输出端口、报头内容和副本数量。

## 11.10 下一步

[第 12 章](./12-外部对象Extern.md)进一步讨论计数器、计量器、寄存器等 extern 的接口、状态与并发语义。
