# 12 · 外部对象 Extern

本章讨论 V1Model extern 的接口、状态与调用约束。接口声明见 [p4c 的 `v1model.p4`](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/p4include/v1model.p4)。

下文采用头文件默认的 `V1MODEL_VERSION=20180101`。报头名沿用 [11.7 节](./11-V1Model架构.md#117-完整示例固定-ipv4-路由实验)的 `hdr.ethernet`、`hdr.ipv4`，标准元数据名为 `sm`。除接口声明和明确标为全局的类型外，代码片段放在 Ingress 中。实例、动作和表位于声明区，调用语句位于 `apply` 或动作体中。

## 12.1 为什么需要 extern

普通局部变量属于当前报文的处理过程。要累计报文数或保存供后续报文读取的数据，需要计数器、计量器、寄存器等由目标管理的状态，P4 程序通过 extern 方法访问这些资源。

Extern 也可以提供无须实例化的函数，如 `hash`、`random`，或向外部系统传递信息的操作，如 `digest`。表项和状态型 extern 的内容可以跨报文保留，函数类接口则按各自约定完成计算或产生副作用。

接口声明规定名称、参数类型和方向，资源容量、操作语义及实现限制需要结合核心库、架构和目标文档确定。

## 12.2 对象、函数与实例

下面摘录默认版本下 `counter` 的接口，程序通过 `v1model.p4` 引入其定义：

```p4
extern counter {
    counter(bit<32> size, CounterType type);
    void count(in bit<32> index);
}
```

构造函数与 extern 类型同名，不声明返回类型，构造实参在编译期确定。实例化和方法调用分别写为：

```p4
counter(1024, CounterType.packets) flow_counter;
```

```p4
flow_counter.count(32w0);
```

实例在编译期建立，计数状态由目标在程序运行期间维护。处理报文时，`flow_counter.count(32w0)` 更新索引 0 的计数。

Extern 函数则没有对象接收者，例如：

```p4
extern void random<T>(out T result, in T lo, in T hi);
```

`V1MODEL_VERSION >= 20200408` 时，三个索引型对象增加了索引类型参数。对应的声明形式为 `counter<bit<32>>(...)`、`meter<bit<32>>(...)`、`register<bit<32>, bit<32>>(...)`，最后一个例子依次指定元素类型和索引类型。切换版本宏时，应同时检查所有实例和调用。

## 12.3 V1Model 的常用 extern

| 接口                                                                  | 主要用途                           |
| --------------------------------------------------------------------- | ---------------------------------- |
| `counter`、`direct_counter`                                           | 按索引或匹配表项统计报文数、字节数 |
| `meter`、`direct_meter`                                               | 按配置的速率和突发量返回颜色       |
| `register`                                                            | 读写跨报文保存的数组元素           |
| `hash`、`random`                                                      | 哈希计算、随机数生成               |
| `verify_checksum`、`update_checksum` 及其 `_with_payload` 版本        | 验证或更新校验和                   |
| `digest`                                                              | 向控制平面报告选定字段             |
| `clone`、`clone_preserving_field_list`                                | 请求镜像副本                       |
| `resubmit_preserving_field_list`、`recirculate_preserving_field_list` | 请求重新处理报文                   |
| `mark_to_drop`                                                        | 设置当前路径使用的丢弃标记         |
| `action_profile`、`action_selector`                                   | 用于表的间接动作与成员选择         |

这些接口有不同的调用位置和控制平面配置方式。本章重点解释前三组状态型对象，特殊报文路径的执行顺序见第 11 章。

## 12.4 `counter`：按调用位置计数

### 12.4.1 声明与调用

以下片段使用已赋值且在合法范围内的用户元数据 `bit<32> flow_id`。

```p4
counter(1024, CounterType.packets_and_bytes) my_counter;

action count_hit() {
    my_counter.count(meta.flow_id);
}
```

`size` 是元素个数。这里有 1024 个计数单元，索引范围为 0~1023。索引来自报文数据时，可在调用前检查范围，或用有界哈希生成索引。

`CounterType.packets`、`bytes`、`packets_and_bytes` 分别声明包数、字节数或两者，P4Info 记录声明的单位。BMv2 的索引型和直接计数器都累加包数与字节数，通过 Thrift CLI 或 P4Runtime 读取时可得到两项统计。[BMv2 的计数实现](https://github.com/p4lang/behavioral-model/blob/1.15.8/include/bm/bm_sim/counters.h#L41-L61)

每执行一次 `count` 就更新一次。先计数再丢弃，已增加的计数仍会保留。

BMv2 按当前报文实例记录的入站长度累计字节。同一轮中修改报头，即使 Egress 读到的 `sm.packet_length` 已变化，计数仍使用本轮的入站长度。

例如，程序为 100 字节的报文添加 6 字节报头，并在每次 Ingress 调用一次 `count`。重提交沿用原来的输入长度，两次分别计 100 字节。重循环把反解析后的报文送回 Parser，两次分别计 100 和 106 字节。

### 12.4.2 控制平面访问

在 `simple_switch_CLI` 中可读取索引 0，写入索引 0，或清零整个数组。

```text
counter_read MyIngress.my_counter 0
counter_write MyIngress.my_counter 0 0 0
counter_reset MyIngress.my_counter
```

`counter_write` 最后两个参数依次是包数和字节数，上面的写入命令将索引 0 清零。

使用 P4Runtime 时，`CounterEntry` 通过 P4Info 中的计数器 ID 和数组索引指定计数单元，`DirectCounterEntry` 通过关联的表项指定计数单元。索引型计数器的读取示例见 [15.6 节](./15-P4Runtime控制平面.md#156-packetinpacketout-与计数器实验)。

### 12.4.3 `direct_counter`：按匹配表项计数

直接计数器通过 `counters` 属性绑定到一张表，每个普通表项各有一个计数单元。

```p4
direct_counter(CounterType.packets) per_entry_ctr;

table count_by_protocol {
    key = { hdr.ipv4.protocol: exact; }
    actions = { NoAction; }
    counters = per_entry_ctr;
    size = 256;
    const default_action = NoAction();
}
```

在确认 IPv4 报头有效后调用 `count_by_protocol.apply()`。命中普通表项时，V1Model 自动计数一次。执行 `NoAction` 的表项也计数，动作中显式调用 `per_entry_ctr.count()` 不会增加计数次数。

BMv2 的默认动作没有对应的直接计数器。需要统计未命中次数时，在 `apply().hit` 为假时调用索引型 `counter`。通过 CLI 读取直接计数器时，用表项句柄作为 `counter_read` 的第二个参数。两种计数器的读数示例见 [12.15 节](#1215-综合示例带命中统计的-ipv4-acl)。

## 12.5 `meter`：返回颜色，由程序决定处理方式

### 12.5.1 声明与调用

计量器按索引保存令牌桶状态，每次调用返回一个颜色，供 P4 程序决定丢弃、修改标记或继续处理。

```p4
meter(1024, MeterType.packets) per_flow_meter;
```

假定 `meta.flow_id` 为 `bit<32>`、`meta.pkt_color` 为 `bit<8>`，在 Ingress 的 `apply` 中检查索引和计量结果。

```p4
if (meta.flow_id >= 1024) {
    mark_to_drop(sm);
    exit;
}
per_flow_meter.execute_meter(meta.flow_id, meta.pkt_color);
if (meta.pkt_color == 2) {
    mark_to_drop(sm);
    exit;
}
```

V1Model 用 0、1、2 分别表示绿、黄、红，结果字段使用至少 2 位的 `bit<W>`。计量使用当前桶状态并覆盖输出字段。本例允许绿色和黄色报文继续处理，丢弃红色报文。

`MeterType.packets` 以报文为单位，每个报文对应 1 个令牌。`MeterType.bytes` 以字节为单位，BMv2 使用当前报文实例的入站字节数。

### 12.5.2 速率与单位

BMv2 使用承诺桶和峰值桶。`simple_switch_CLI` 按 `CIR:CBS PIR:PBS` 的顺序配置两个桶的速率和容量。下面为索引 0 配置计量参数。

```text
meter_set_rates MyIngress.per_flow_meter 0 0.001:10 0.002:20
```

对于本节按报文计量的例子，承诺信息速率 CIR 为每秒 1000 个报文，承诺突发容量 CBS 为 10 个报文。峰值信息速率 PIR 为每秒 2000 个报文，峰值突发容量 PBS 为 20 个报文。

| 配置接口                | packets meter 的速率单位 | bytes meter 的速率单位 |
| ----------------------- | ------------------------ | ---------------------- |
| `simple_switch_CLI`     | 报文/微秒                | 字节/微秒              |
| P4Runtime `MeterConfig` | 报文/秒                  | 字节/秒                |

同一速率改用 P4Runtime 配置时，CLI 的速率值乘以 100 万。突发容量继续使用报文数或字节数。

设置速率时，两个桶按各自的容量装满，之后随时间补充令牌。峰值桶令牌不足时返回红色。峰值桶足够但承诺桶不足时返回黄色，只从峰值桶扣除令牌。两个桶都足够时返回绿色，并从两个桶扣除令牌。未配置的计量单元返回绿色。[BMv2 的令牌桶实现](https://github.com/p4lang/behavioral-model/blob/1.15.8/src/bm_sim/meters.cpp#L26-L93)

### 12.5.3 `direct_meter`

直接计量器通过 `meters` 属性绑定到表，每个普通表项有独立的计量状态。`read` 指定接收颜色的结果字段。

```p4
direct_meter<bit<8>>(MeterType.packets) source_meter;

action read_source_color() {
    source_meter.read(meta.pkt_color);
}
table metered_sources {
    key = { hdr.ipv4.src: exact; }
    actions = { read_source_color; NoAction; }
    meters = source_meter;
    size = 1024;
    const default_action = NoAction();
}
```

确认 IPv4 报头有效后，在 `apply` 中根据命中结果和颜色决定去向。

```p4
meta.pkt_color = 0;
if (metered_sources.apply().hit) {
    if (meta.pkt_color == 2) {
        mark_to_drop(sm);
        exit;
    }
}
```

`p4c` 的 BMv2 后端要求表中至少一个动作调用 `read`，同一直接计量器的所有 `read` 都写入同一个字段。命中任意普通表项时，该字段都会收到计量结果，包括执行 `NoAction` 的表项。未命中时，本例保留预设颜色并继续处理。[BMv2 的直接计量调用](https://github.com/p4lang/behavioral-model/blob/1.15.8/src/bm_sim/match_tables.cpp#L102-L108)

为表项配置速率时，Thrift CLI 使用 `table_add` 返回的句柄，P4Runtime 的 `DirectMeterEntry` 使用表项描述。例如，句柄为 0 时可以这样配置和读取。

```text
meter_set_rates MyIngress.source_meter 0 0.001:10 0.002:20
meter_get_rates MyIngress.source_meter 0
```

BMv2 复用已删除表项的槽位时，新表项可能沿用原有速率和剩余令牌。为新表项配置速率会按指定容量重新装满两个桶。[BMv2 的表项槽位与计量状态](https://github.com/p4lang/behavioral-model/blob/1.15.8/src/bm_sim/match_units.cpp#L700-L704)

## 12.6 `register`：跨报文保存数据

### 12.6.1 元素类型与读写

```p4
register<bit<32>>(1024) pkt_count;
```

这声明 1024 个 32 位元素，索引范围为 0~1023。需要保存多个字段时，可以用 `++` 拼成一个 `bit<W>` 值，再用切片取回。BMv2 后端会拒绝以结构体为元素的寄存器。

`read` 的参数依次是输出值和索引，`write` 的参数依次是索引和输入值。调用以下动作前，先确认 `meta.flow_id < 1024`。

```p4
action increment_count() {
    bit<32> value;
    @atomic {
        pkt_count.read(value, meta.flow_id);
        value = value + 1;
        pkt_count.write(meta.flow_id, value);
    }
}
```

`bit<32>` 加法按模 2³² 回绕。BMv2 新建的寄存器数组从零开始。以下命令使用 `MyIngress` 中的 `pkt_count`。写入后，对索引 0 执行一次 `increment_count`，再读取该元素可得到 0。`register_reset` 清零整个数组。

```text
register_write MyIngress.pkt_count 0 4294967295
register_read MyIngress.pkt_count 0
register_reset MyIngress.pkt_count
```

`p4c` 的 BMv2 后端也接受 `register<int<W>>`。在 BMv2 上，从 `register<int<8>>` 将 `0x80` 读到 `int<8>` 变量 `value` 后，`value < 0` 得到假。需要有符号运算时，可用 `register<bit<W>>` 保存位串，读回后显式转为 `int<W>`。

### 12.6.2 原子性与 BMv2 的实现边界

单次 extern 方法调用是原子操作。把一次 `read` 和一次 `write` 分开执行时，两个报文可能都读到 10，再各自写入 11，丢失一次递增。需要整个读改写序列原子执行时，用 `@atomic` 标注该范围。后端无法实现所标范围时，应拒绝编译并给出诊断。

BMv2 在每个动作执行期间锁住所访问的整个寄存器数组。上例的读、改、写在同一个动作内，因此与访问相同数组的其他报文动作互斥。实测同一动作有无 `@atomic` 都能完成全部递增。[BMv2 的动作执行与寄存器锁](https://github.com/p4lang/behavioral-model/blob/1.15.8/src/bm_sim/actions.cpp#L433-L437)

将读取与写回拆到两张表后，`p4c` 的 BMv2 后端仍接受跨表的 `@atomic`，生成的两个动作各自加锁。实测四个 Egress 线程更新同一元素时，跨表版本仍会丢失递增。需要原子读改写时，将它们放在同一个动作里。

### 12.6.3 适用范围

寄存器可保存计数、时间戳、状态位或流指纹。实现按流保存的状态时，还需设计索引、有效位、冲突处理和老化机制，明确多个流落入同一槽位时如何处理。

Thrift 寄存器接口使用有符号 64 位整数。读取 `bit<64>` 或更宽的元素时，大于 2⁶³ − 1 的值会被读成这个上限。需要通过 Thrift 完整读回无符号元素时，位宽可选 63 位及以下。[BMv2 的 Thrift 寄存器读取](https://github.com/p4lang/behavioral-model/blob/1.15.8/src/bm_runtime/Standard_server.cpp#L973-L984)

按本教程安装 Ubuntu 软件包时，用上面的 Thrift 命令读写寄存器。P4Runtime 的 `RegisterEntry` 支持情况及读写方式见 [15.3 节](./15-P4Runtime控制平面.md#153-rpc-与批量操作)。

## 12.7 `hash`

```p4
extern void hash<O, T, D, M>(out O result, in HashAlgorithm algo,
                             in T base, in D data, in M max);
```

V1Model 枚举包含 `identity`、`random`、`csum16`、`xor16`、`crc16`、`crc16_custom`、`crc32`、`crc32_custom`。具体调用仍须满足目标对算法、位宽和数据布局的限制。

假定 `meta.ecmp_hash` 为 `bit<32>`，下面在有效 IPv4 报头上选取 8 个桶之一：

```p4
if (hdr.ipv4.isValid()) {
    hash(meta.ecmp_hash, HashAlgorithm.crc32, 32w0,
         { hdr.ipv4.src, hdr.ipv4.dst, hdr.ipv4.protocol }, 32w8);
}
```

此例以地址和协议号作为哈希输入。加入 TCP/UDP 端口前，必须先确认相应报头已成功解析且有效。非首片 IPv4 分片应按分片策略处理，不能从其负载起点直接读取 TCP/UDP 端口。

桶范围、运行时实参和结果位宽见 [11.5.3 节](./11-V1Model架构.md#1153-hash)。多个输入可能落入同一桶，按桶号保存流状态时需处理碰撞。

完整选路实验见仓库的 [ECMP 示例](../examples/05-ecmp/README.md)。它对 TCP/UDP 五元组计算哈希，用两张普通表配置 ECMP 组与下一跳。该例在解析传输层报头前拒绝所有 IPv4 分片，输入范围和验证方法见示例说明。

## 12.8 校验和接口

`verify_checksum` 用于 `VerifyChecksum`，其校验和值参数为 `in`。`update_checksum` 用于 `ComputeChecksum`，对应参数为 `inout`。验证失败通过 `checksum_error` 报告，由程序决定是否丢弃。

计算元组必须覆盖协议要求的字段，算法和结果位宽需要目标支持。带 `_with_payload` 后缀的接口还纳入 Parser 未解析的字节，计算时需核对这部分是否含有协议长度以外的填充。完整声明和 IPv4 示例见 [11.5.2 节](./11-V1Model架构.md#1152-校验和验证与更新)。

V1Model 的旧 `Checksum16` 对象已弃用，只提供接收数据参数的 `get(data)`。VSS 的同名对象使用 `clear`、`update`、`remove` 和 `get()`，不能互换。两种接口的来源见 [6.12 节](./06-Parser解析器.md#612-parser-里的局部变量与实例)。

## 12.9 `digest`：向控制平面报告数据

典型用途是 MAC 学习：当源地址尚未登记时，上报源 MAC 和入端口，由控制平面更新学习表与转发表。

在 Ingress 中调用以下接口。

```p4
extern void digest<T>(in bit<32> receiver, in T data);
```

在程序全局声明 `mac_learn_t`，用它描述学习摘要中的源 MAC 和入端口。

```p4
struct mac_learn_t {
    bit<48> src_mac;
    bit<9> port;
}
```

再在 Ingress 声明动作和表：

```p4
action learn() {
    digest<mac_learn_t>(1, { hdr.ethernet.src, sm.ingress_port });
}
table smac_table {
    key = { hdr.ethernet.src: exact; }
    actions = { NoAction; learn; }
    size = 1024;
    const default_action = learn();
}
```

确认 Ethernet 报头有效后调用 `smac_table.apply()`，控制平面为已学习的源地址安装 `NoAction` 表项。

摘要的取值时机、`receiver` 和批次确认见 [11.5.6 节](./11-V1Model架构.md#1156-digest)。未知源地址持续到来时会反复触发默认动作，上报频率需结合数据平面策略和控制平面的处理能力安排。

## 12.10 克隆与元数据保留

在 Ingress 调用 `clone(CloneType.I2E, 100)`，请求按会话 100 创建镜像副本，E2E 克隆则在 Egress 请求。会话必须事先配置，例如：

```text
mirroring_add 100 3
```

这将会话 100 的副本送往已绑定的端口 3。

普通 `clone` 不保留用户元数据。需要保留原入端口时，在程序全局的用户元数据类型中标注相应字段：

```p4
struct metadata {
    @field_list(1)
    bit<9> original_in_port;
}
```

在普通入站路径的 Ingress 设置 `meta.original_in_port = sm.ingress_port`，再调用 `clone_preserving_field_list(CloneType.I2E, 100, 1)`。保留值取自该次 Ingress 结束时，E2E 则取自 Egress 结束时。报文字节来源与递归克隆限制见 [11.5.5 节](./11-V1Model架构.md#1155-clone-与元数据保留)。

## 12.11 重提交与重循环

在 Ingress 调用 `resubmit_preserving_field_list(1)` 可请求重提交，在 Egress 调用 `recirculate_preserving_field_list(1)` 可请求重循环。索引 1 选择用户元数据中标有 `@field_list(1)` 的字段。报文字节、字段取值时机和实例类型见 [11.5.7 节](./11-V1Model架构.md#1157-重提交与重循环)。

下面用用户元数据限制重循环次数。在 BMv2 上，普通入站报文的 `recirculations` 初始值为 0。

```p4
struct metadata {
    @field_list(1)
    bit<8> recirculations;
}
```

在 Egress 的 `apply` 中检查计数，最多请求两次重循环。

```p4
if (meta.recirculations < 2) {
    recirculate_preserving_field_list(1);
    meta.recirculations = meta.recirculations + 1;
}
```

重循环后若继续普通单播，Egress 中的 `sm.instance_type` 仍为 0。循环次数以保留的计数为准，Parser 初始化时应保留该字段。

## 12.12 `random`

```p4
bit<16> sample;
random(sample, 16w0, 16w100);
```

结果范围包含 0 和 100，共 101 个整数。上下界检查和 BMv2 的位宽行为见 [11.5.4 节](./11-V1Model架构.md#1154-random)。

## 12.13 自定义 extern 的实现边界

`p4test` 检查自定义 extern 的声明和调用。对于没有专用转换的 extern，`p4c-bm2-ss` 默认报错。启用 `--emit-externs` 后，BMv2 JSON 会记录对象实例和构造参数，并在动作中写入调用所用的原语。通用导出支持整数常量和字符串构造实参。[BMv2 后端的 extern 导出](https://github.com/p4lang/p4c/blob/v1.2.5.17/backends/bmv2/common/extern.cpp#L45-L114)

以 BMv2 的 `custom_extern` 示例为例，C++ 代码用 `BM_REGISTER_EXTERN` 注册 `CustomCounter` 类型，用 `BM_REGISTER_EXTERN_METHOD` 注册对象方法，用 `BM_REGISTER_EXTERN_FUNCTION` 注册独立函数 `custom_set`。JSON 中的 `_CustomCounter_read` 原语接收实例和方法实参，`custom_set` 原语直接使用函数名。[BMv2 的 custom_extern 示例](https://github.com/p4lang/behavioral-model/blob/1.15.8/examples/custom_extern/README.md)

使用目标配套的 BMv2 头文件，在示例目录编译 P4 程序和共享库，再启动交换机装载它们。

```bash
p4test --std p4-16 example.p4
p4c-bm2-ss --std p4-16 --emit-externs -o example.json example.p4
make -C extern_lib
simple_switch example.json -- --load-modules=./extern_lib/definition.so
```

`simple_switch` 先加载共享库，再解析 JSON 中的 extern。缺少所需的类型、方法或函数注册时，交换机在装载阶段报错。按示例在启动命令中绑定端口 0 和 1 后，可从端口 0 输入报文，在端口 1 检查 Ethernet 头之后的前三个字节 `bd 11 01`。

P4 允许在对象实例的初始化器中实现 `abstract` 方法。

BMv2 的通用导出不包含初始化器中的 P4 回调体。实测改变回调体后，生成的 JSON 相同，交换机只执行共享库中注册的方法。

## 12.14 语言、架构与目标各自规定什么

P4 定义 extern 的声明、类型检查、参数传递、实例化和基本并发规则。核心库还定义了部分 extern 的语义。计数、计量、寄存器及报文复制的具体行为由架构接口定义，目标决定支持范围和资源限制。

移植时应逐项比较接口、位宽、索引范围、初始化、原子性和控制平面表示。使用 PSA 等标准架构时，也应核对目标支持的特性与容量。

## 12.15 综合示例：带命中统计的 IPv4 ACL

下面的 Control 可直接替换 [11.7 节完整程序](./11-V1Model架构.md#117-完整示例固定-ipv4-路由实验)中的 `MyIngress`，其余类型和处理块保留。先检查输入，再执行 ACL，允许的报文继续查固定路由，拒绝和未命中的报文丢弃。ACL 使用 IPv4 地址和协议号作为匹配键。

本节与仓库 [ACL 示例](../examples/04-acl/README.md)都演示命中计数，但策略和转发方式不同：

| 项目         | 本节 `extern-acl.p4`                                 | 编号示例 04                      |
| ------------ | ---------------------------------------------------- | -------------------------------- |
| ACL 键       | 源、目的 IPv4 地址为三元匹配，协议号为精确匹配       | 五元组，五个字段均为三元匹配     |
| ACL 未命中   | 默认拒绝，记录 `acl_miss[0]`                         | 默认允许，同样记录 `acl_miss[0]` |
| 允许后的处理 | 查固定 IPv4 路由，改写 MAC、递减 TTL 并更新校验和    | 查静态二层表，保持报文字节不变   |
| IPv4 分片    | 只按 IPv4 报头中的地址和协议号过滤，不检查传输层端口 | 在查询 ACL 前拒绝首片和后续片    |

下面的代码和命令均针对本节的 `extern-acl.p4`，编号示例 04 的命令及拓扑配置见其 README。

```p4
control MyIngress(inout headers hdr, inout metadata meta,
                  inout standard_metadata_t sm) {
    direct_counter(CounterType.packets_and_bytes) acl_ctr;
    counter(1, CounterType.packets_and_bytes) acl_miss;
    bool permitted;

    action acl_permit() { permitted = true; }
    action acl_drop() { permitted = false; }
    table acl {
        key = {
            hdr.ipv4.src: ternary;
            hdr.ipv4.dst: ternary;
            hdr.ipv4.protocol: exact;
        }
        actions = { acl_permit; acl_drop; }
        counters = acl_ctr;
        size = 512;
        const default_action = acl_drop();
    }
    action drop() { mark_to_drop(sm); }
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
        permitted = false;
        if (!acl.apply().hit) {
            acl_miss.count(0);
        }
        if (!permitted) {
            drop();
            exit;
        }
        ipv4_lpm.apply();
    }
}
```

将组合后的完整程序保存为 `extern-acl.p4`，编译：

```bash
p4test --std p4-16 extern-acl.p4
p4c-bm2-ss --std p4-16 --arch v1model -o extern-acl.json extern-acl.p4
```

可沿用第 14 章的两条 veth 链路，用 `extern-acl.json` 启动 `simple_switch`，绑定端口 1 和 2。[创建链路](./14-BMv2编译与运行.md#1441-手工创建-namespace-与-veth) [启动命令](./14-BMv2编译与运行.md#1431-simple_switch)

在 `simple_switch_CLI` 中配置两条规则。第一条允许从 `10.0.1.0/24` 发往 `10.0.2.0/24` 的 UDP，第二条以更高优先级拒绝其中源地址为 `10.0.1.9` 的报文。

```text
table_add MyIngress.acl MyIngress.acl_permit 10.0.1.0&&&255.255.255.0 10.0.2.0&&&255.255.255.0 17 => 10
table_add MyIngress.acl MyIngress.acl_drop 10.0.1.9&&&255.255.255.255 10.0.2.0&&&255.255.255.0 17 => 5
```

CLI 命令末尾的 10 和 5 是表项优先级，数值较小者优先，因此重叠时拒绝规则获选。这与 P4Runtime 的数值方向不同，见 [8.8 节](./08-匹配动作表.md#88-表项优先级)。

读取直接计数器时，使用 `table_add` 返回的表项句柄。以下以允许规则的句柄为 0、拒绝规则的句柄为 1 为例。未命中计数使用独立的 `acl_miss[0]`。

```text
counter_read MyIngress.acl_ctr 0
counter_read MyIngress.acl_ctr 1
counter_read MyIngress.acl_miss 0
```

从仓库根目录运行以下命令，在 `p14h1` 发送四个 128 字节的 Ethernet 帧。发包前后各读取一次计数器，并在 `p14s2` 抓包核对转发结果。[Python 环境](./01-环境搭建.md#133-python-解释器与依赖)

```bash
sudo ip netns exec p14h1 build/p4-tools/bin/python - <<'PY'
from scapy.all import Ether, IP, Raw, TCP, UDP, sendp

def frame(src, transport, ttl=64, dst="10.0.2.2"):
    packet = Ether(src="02:00:00:00:00:01", dst="02:00:00:00:00:02")
    packet = packet / IP(src=src, dst=dst, ttl=ttl) / transport
    return packet / Raw(b"\x5a" * (128 - len(packet)))

sendp([
    frame("10.0.1.1", UDP(dport=9000)),
    frame("10.0.1.9", UDP(dport=9000)),
    frame("10.0.1.1", TCP(dport=9000)),
    frame("10.0.1.1", UDP(dport=9000), ttl=1),
], iface="eth0", verbose=False)
PY
```

| 发包顺序 | 源地址与协议            | 处理结果                                   | 计数变化                               |
| -------- | ----------------------- | ------------------------------------------ | -------------------------------------- |
| 1        | `10.0.1.1`，UDP，TTL 64 | 从端口 2 转发，改写 MAC 和校验和，TTL 减 1 | 允许规则增加 1 个报文和 128 字节       |
| 2        | `10.0.1.9`，UDP，TTL 64 | 命中拒绝规则后丢弃                         | 拒绝规则增加 1 个报文和 128 字节       |
| 3        | `10.0.1.1`，TCP，TTL 64 | ACL 未命中，执行默认拒绝                   | `acl_miss[0]` 增加 1 个报文和 128 字节 |
| 4        | `10.0.1.1`，UDP，TTL 1  | 在 ACL 前丢弃                              | 三个计数单元均无增量                   |

要观察 ACL 允许后在路由阶段丢弃的情况，增加一条允许发往 `10.0.3.2` 的规则。

```text
table_add MyIngress.acl MyIngress.acl_permit 10.0.1.0&&&255.255.255.0 10.0.3.2&&&255.255.255.255 17 => 15
```

将前面的发送列表改成一帧 `frame("10.0.1.1", UDP(dport=9000), dst="10.0.3.2")`，重新发包。用新增规则的句柄读取直接计数器，可见它增加 1 个报文和 128 字节。固定路由表没有匹配项，端口 2 无输出。

## 12.16 本章小结

使用状态型 extern 时，先确定状态按数组索引访问还是绑定匹配表项，再核对更新时机、结果有效性和并发边界。计数器累计包数和字节数，计量器返回供策略判断的颜色，寄存器保存程序自行维护的数据。

## 12.17 下一步

[第 13 章](./13-注解与高级特性.md)继续讨论注解、静态断言、泛型等特性，其中注解的语义需要与编译器和目标支持一起检查。
