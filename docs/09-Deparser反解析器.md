# 09 · Deparser 反解析器

本章介绍 `packet_out.emit` 如何把报头序列化为输出数据，以及它与有效位、未解析负载和校验和的关系。

本章的 Ethernet 和 VLAN 代码片段使用 9.6 节定义的报头类型及 V1Model 接口。

## 9.1 Deparser 的职责

P4<sub>16</sub> 没有专用的 `deparser` 关键字，反解析由带 `packet_out` 参数的控制块完成，具体接口由架构规定。Deparser 按程序指定的顺序输出有效报头。

在 BMv2 `simple_switch` 的普通转发路径上，未解析负载从 Parser 的最终游标处开始。[BMv2 的报文重组代码](https://github.com/p4lang/behavioral-model/blob/bdc839670cb057fbb6ebac3283a28118a274f14c/src/bm_sim/deparser.cpp#L41-L81)

```mermaid
flowchart TB
    H[报头当前值] --> E[按 emit 顺序序列化有效报头]
    E --> O[输出报文]
    P[Parser 游标之后的字节] -->|接在序列化报头之后| O
```

## 9.2 一个最小 Deparser

```p4
control MyDeparser(packet_out packet, in headers hdr) {
    apply {
        packet.emit(hdr.ethernet);
        packet.emit(hdr.vlan);
    }
}
```

输出顺序由实际执行的 `emit` 调用顺序决定。对常见的 Ethernet → VLAN → IPv4 → TCP 报文，Parser 从外层到内层提取，Deparser 也按外层到内层输出。

在 V1Model 接口中，`hdr` 的方向为 `in`，Deparser 不能通过它改写字段或有效位。应在之前的 Ingress、Egress 或相应校验和块完成修改。

## 9.3 `packet_out.emit` 的语义

`core.p4` 声明了 `packet_out` 接口。

```p4
extern packet_out {
    void emit<T>(in T hdr);
}
```

`emit` 根据实参类型决定怎样展开报头。

| 对象           | 输出规则                                                     |
| -------------- | ------------------------------------------------------------ |
| `header`       | 有效时按字段声明顺序输出，无效时不输出任何位                 |
| 报头栈         | 按索引从小到大处理每个元素，跳过无效元素                     |
| `header_union` | 输出其中有效的成员，没有有效成员时不输出                     |
| `struct`       | 按字段声明顺序递归输出，各字段须为可输出的报头或报头聚合类型 |

若结构体还含有 `bit<W>`、枚举或 `error` 字段，应把要输出的报头分别传给 `emit`。直接传入这些标量或整个混合结构体会导致编译错误。

报头有效位不进入报文，字段按声明顺序紧邻排列，不自动插入填充位。整数高位在前。各层报头的输出由 `emit` 调用明确安排，协议标识、长度和校验和由程序显式维护。

对同一个有效报头调用两次 `emit`，输出中就有两份报头。

## 9.4 新增或删除 VLAN 报头

为无 VLAN 的帧增加一层标签时，需要同时初始化新报头、设置有效位并修改外层 EtherType。以下动作要求 `hdr.ethernet` 有效，且 `hdr.vlan` 当前无效：

```p4
action push_vlan() {
    hdr.vlan.setValid();
    hdr.vlan.pcp = 0;
    hdr.vlan.dei = 0;
    hdr.vlan.vid = 100;
    hdr.vlan.etherType = hdr.ethernet.etherType;
    hdr.ethernet.etherType = 0x8100;
}
```

这里先调用 `setValid()`，再逐一写入字段，使 VLAN 报头在输出前完成初始化。`setValid()` 只设置有效位，字段值由后续赋值确定。

Ethernet 的 EtherType 为 `0x8100` 时，后面应紧跟完整的四字节 VLAN 标签。若只改 EtherType 而没有有效的 VLAN 报头，`emit(hdr.vlan)` 会跳过它，接收端将把负载开头误作标签。

删除已提取的 VLAN 时，先恢复外层 EtherType，再使标签无效：

```p4
action pop_vlan() {
    hdr.ethernet.etherType = hdr.vlan.etherType;
    hdr.vlan.setInvalid();
}
```

调用本动作前，VLAN 报头必须有效。恢复 EtherType 与使标签无效共同完成移除，有效性的通用规则见 [5.8 节](./05-类型系统.md#58-header带有效位的报头)。

## 9.5 常见输出对象

### 9.5.1 单个报头

```p4
packet.emit(hdr.ethernet);
```

报头有效时输出所有字段，包括未修改的字段。

### 9.5.2 报头结构体

9.6 节的 `headers` 按 Ethernet、VLAN 的顺序声明字段，因此可以写成：

```p4
packet.emit(hdr);
```

这与依次输出这两个成员具有相同的顺序。嵌套结构体也一样，每个字段递归输出完毕后才处理下一字段。需要自定顺序时，逐个调用 `emit`。在本教程的编译环境中，直接传入列表，如 `packet.emit({ hdr.vlan, hdr.ethernet });`，会触发 `Compiler Bug` 报错。

结构体自身没有报头有效位，各个报头是否输出由其有效位决定。

### 9.5.3 报头栈

假设 `hdr.mpls` 是已经定义的报头栈：

```p4
packet.emit(hdr.mpls);
```

输出按索引递增顺序进行，跳过无效元素。例如，索引 0、2 有效而索引 1 无效时，输出由元素 0 和 2 的内容紧接组成。

### 9.5.4 报头联合体

假设 `hdr.network` 是包含 IPv4、IPv6 报头的联合体：

```p4
packet.emit(hdr.network);
```

联合体最多有一个有效成员，输出该成员的内容。将另一个成员设为有效，会使原成员无效，并改变输出内容，相关规则见 [5.10 节](./05-类型系统.md#510-报头联合体-header_union)。

## 9.6 完整示例：增加或移除最外层 VLAN

下面的 V1Model 程序可以保存为 `deparser-demo.p4`。输入最外层 EtherType 为 `0x8100` 时，它提取并移除一层标签。其他输入增加一层 VID 为 100 的 `0x8100` 标签，处理成功后从原入端口发回。

```p4
#include <core.p4>
#include <v1model.p4>

header ethernet_t {
    bit<48> dst;
    bit<48> src;
    bit<16> etherType;
}
header vlan_t {
    bit<3> pcp;
    bit<1> dei;
    bit<12> vid;
    bit<16> etherType;
}
struct headers {
    ethernet_t ethernet;
    vlan_t vlan;
}
struct metadata { }

parser MyParser(packet_in packet, out headers hdr,
                inout metadata meta, inout standard_metadata_t sm) {
    state start {
        packet.extract(hdr.ethernet);
        transition select(hdr.ethernet.etherType) {
            0x8100: parse_vlan;
            default: accept;
        }
    }
    state parse_vlan {
        packet.extract(hdr.vlan);
        transition accept;
    }
}
control MyVerifyChecksum(inout headers hdr, inout metadata meta) {
    apply { }
}
control MyIngress(inout headers hdr, inout metadata meta,
                  inout standard_metadata_t sm) {
    action push_vlan() {
        hdr.vlan.setValid();
        hdr.vlan.pcp = 0;
        hdr.vlan.dei = 0;
        hdr.vlan.vid = 100;
        hdr.vlan.etherType = hdr.ethernet.etherType;
        hdr.ethernet.etherType = 0x8100;
    }
    action pop_vlan() {
        hdr.ethernet.etherType = hdr.vlan.etherType;
        hdr.vlan.setInvalid();
    }
    apply {
        if (sm.parser_error != error.NoError) {
            mark_to_drop(sm);
            exit;
        }
        if (hdr.vlan.isValid()) {
            pop_vlan();
        } else {
            push_vlan();
        }
        sm.egress_spec = sm.ingress_port;
    }
}
control MyEgress(inout headers hdr, inout metadata meta,
                 inout standard_metadata_t sm) {
    apply { }
}
control MyComputeChecksum(inout headers hdr, inout metadata meta) {
    apply { }
}
control MyDeparser(packet_out packet, in headers hdr) {
    apply {
        packet.emit(hdr.ethernet);
        packet.emit(hdr.vlan);
    }
}

V1Switch(MyParser(), MyVerifyChecksum(), MyIngress(), MyEgress(),
         MyComputeChecksum(), MyDeparser()) main;
```

在保存文件的目录编译：

```bash
p4test --std p4-16 deparser-demo.p4
p4c-bm2-ss --std p4-16 --arch v1model -o deparser-demo.json deparser-demo.p4
```

加载 JSON 并绑定实验端口后，可以构造 Ethernet 帧检查输出：

| 输入                            | 预期输出                                                                    |
| ------------------------------- | --------------------------------------------------------------------------- |
| 无 `0x8100` 外层标签            | 增加四字节标签：PCP 为 0、DEI 为 0、VID 为 100，原 EtherType 放入 VLAN 报头 |
| 最外层为 `0x8100` 标签          | 移除最外层四字节标签，将其内层 EtherType 恢复到 Ethernet 报头               |
| 两层 `0x8100` 标签              | 只移除最外层，内层标签随未解析部分保留                                      |
| Ethernet 或所需 VLAN 报头被截断 | 解析失败，Ingress 丢弃                                                      |

本例将最外层的 `0x8100` 识别为待移除标签。若最外层为 `0x88A8`，则新增一层 `0x8100` 标签，原有内容保留在其后。IPv4、TCP 等后续报头保持未解析，增加或移除 VLAN 不改变这些报头及其负载，因此本例不需要重算 IP 或传输层校验和。

检查时应比较输出与输入之间的四字节长度变化、EtherType 的恢复或替换，以及标签字段和后续负载的内容。文件端口的比较方法见 [9.9 节](#99-哪些数据会出现在输出中)。

## 9.7 Deparser 中能写哪些逻辑

本教程的 BMv2 后端在编译期确定 Deparser 的报头输出顺序。到运行时，`simple_switch` 按这个顺序检查各报头的有效位并输出。[p4c 的 BMv2 Deparser 转换代码](https://github.com/p4lang/p4c/blob/v1.2.5.17/backends/bmv2/common/deparser.cpp#L10-L82)

| 源码写法                                             | 在 Deparser 中的结果                   |
| ---------------------------------------------------- | -------------------------------------- |
| 顺序调用 `emit`，包括用 `{ }` 分组                   | 按调用顺序生成报头序列                 |
| 能在编译期化简的 `if`/`switch`                       | 只保留所选分支中的调用                 |
| 函数或子 Control 封装顺序 `emit`                     | 能内联成顺序调用时可以使用             |
| 无条件 `return` 或 `exit`                            | 输出此前的有效报头，随后接上未解析负载 |
| 运行时 `if`/`switch`、表应用、封装 `emit` 的动作调用 | `p4test` 可通过，BMv2 后端拒绝         |

例如，可以在 `MyDeparser` 外定义下面的函数，在 `apply` 中调用 `emit_tag(packet, hdr.vlan);`。编译器会把函数体展开为 `emit` 调用。

```p4
void emit_tag(packet_out packet, in vlan_t tag) {
    packet.emit(tag);
}
```

`if (hdr.vlan.isValid())` 依赖当前报文。只需按有效位选择输出时，直接写 `packet.emit(hdr.vlan);`。如果是否输出还取决于其他字段，在 Ingress 或 Egress 中判断条件并设置有效位，同时更新对应的协议字段。9.6 节的 `push_vlan` 和 `pop_vlan` 使用了这种做法。

### 9.7.1 校验和的处理位置

V1Model 在 `VerifyChecksum` 中调用 `verify_checksum`，在 `ComputeChecksum` 中调用 `update_checksum`。各自的 `_with_payload` 版本也放在对应的块中。BMv2 在 Egress 处理完成后、Deparser 序列化前更新校验和。需要按报文决定是否计算时，将条件作为第一个实参传入。校验和块内的运行时 `if` 会被 BMv2 后端拒绝。[V1Model 的校验和接口](https://raw.githubusercontent.com/p4lang/p4c/v1.2.5.17/p4include/v1model.p4)

PSA 的 `InternetChecksum` 可用于 Parser 和 Deparser。PSA 的 IPv4 示例在 Ingress Parser 验证校验和，在 Egress Deparser 写回校验和后输出报头。[PSA 1.2 的 InternetChecksum 示例](https://p4.org/wp-content/uploads/sites/53/p4-spec/docs/PSA-v1.2.html#sec-checksum-examples)

第 6 章的完整示例可换用下面的 `MyComputeChecksum`，重算无选项 IPv4 报头的校验和。[第 6 章完整示例](./06-Parser解析器.md#614-完整示例ethernet单层-vlan-与-ipv4-选项)

```p4
control MyComputeChecksum(inout headers hdr, inout metadata meta) {
    apply {
        update_checksum(
            hdr.ipv4.isValid() && hdr.ipv4.ihl == 5,
            { hdr.ipv4.version, hdr.ipv4.ihl, hdr.ipv4.diffserv,
              hdr.ipv4.totalLen, hdr.ipv4.identification,
              hdr.ipv4.flags, hdr.ipv4.fragOffset,
              hdr.ipv4.ttl, hdr.ipv4.protocol,
              hdr.ipv4.src, hdr.ipv4.dst },
            hdr.ipv4.hdrChecksum,
            HashAlgorithm.csum16);
    }
}
```

数据元组按 IPv4 报头顺序排列，省略原 `hdrChecksum`。条件为假时，该字段保留原值。例如，IHL 大于 5 的报文若在 Egress 被递减 TTL，这条调用会保留旧校验和。

第 6 章的 Parser 将 IPv4 选项及报头内填充提取到 `hdr.options.data`。要覆盖带选项的报头，保留原调用，再增加一条 `update_checksum`，条件用 `hdr.ipv4.isValid() && hdr.options.isValid()`，并在数据元组末尾追加 `hdr.options.data`。BMv2 按该字段的实际长度计算。

IPv4 报头校验和只覆盖 IHL 指定的报头。`update_checksum_with_payload` 还会纳入 Parser 未消耗的字节，例如 IP 负载和帧尾的 Ethernet 填充。[RFC 791 第 3.1 节](https://www.rfc-editor.org/rfc/rfc791)

## 9.8 位宽、字节对齐与 `varbit`

在 BMv2 上，定长报头的总位宽须为 8 的倍数。只含一个 `bit<4>` 字段的报头能通过 `p4test`，`p4c-bm2-ss` 会拒绝它。单个字段可以小于一字节。例如，VLAN 的 PCP、DEI、VID 分别占 3、1、12 位，加上 16 位 EtherType 共 32 位，各字段紧邻排列。

含 `varbit<W>` 的报头应让定长字段的总位宽和上限 `W` 分别为 8 的倍数。`p4c-bm2-ss` 检查的是两者之和。`bit<4>` 加 `varbit<12>` 的最大宽度为 16 位，能生成 JSON，`simple_switch` 收到首帧时会因定长部分未对齐触发断言。[BMv2 的报头构造代码](https://github.com/p4lang/behavioral-model/blob/bdc839670cb057fbb6ebac3283a28118a274f14c/src/bm_sim/headers.cpp#L118-L150)

BMv2 在解析时另行检查 `extract` 请求的实际位数。即使 `extract(hdr.left, 32w12)` 通过了编译，执行到该调用时也会报 `error.ParserInvalidArgument`。见 [6.6.2 节](./06-Parser解析器.md#662-可变宽度-extracthdr-bits)。

`emit` 按 `varbit` 的实际宽度输出。含 16 位 `kind` 和 `varbit<32> data` 的报头，提取 16 位 `data` 后输出共 4 字节。用 `extract(hdr.left, 32w0)` 提取时只读取 `kind`，该报头有效，输出也只有 `kind` 的 2 字节。

同类型 `varbit` 字段赋值会复制数据和实际宽度。假设有效报头 `hdr.left` 的字节为 `10 20 00 34`，`hdr.right` 原为 `30 40 98`。执行 `hdr.right.data = hdr.left.data;` 后，输出 `hdr.right` 得到 `30 40 00 34`。若执行整体赋值 `hdr.right = hdr.left;`，固定字段和有效位也一并复制，输出 `10 20 00 34`。新报头若用 `setValid()` 标记有效，仍需先初始化定长字段和 `varbit` 再输出。

## 9.9 哪些数据会出现在输出中

| 数据                                 | BMv2 普通路径中的处理                  |
| ------------------------------------ | -------------------------------------- |
| 有效且被 `emit` 的报头               | 输出当前字段值，包括未修改字段         |
| 无效报头                             | 跳过，不保留占位字节                   |
| 已提取但没有被输出的报头             | 相应输入字节不再自动保留               |
| Parser 用 `advance` 等操作跳过的数据 | 已被消耗，不会自动重新出现             |
| Parser 游标之后的字节                | 原样接在 Deparser 输出的报头之后       |
| 仅用 `lookahead` 查看过的字节        | 游标未移动，仍属于未解析负载           |
| 普通元数据                           | 需要传送时，应明确编码到输出报头字段中 |

例如，Parser 在 Ethernet 后提取 `12 34`，用 `advance(16)` 跳过 `56 78`，再提取 `9a bc`。剩下的 `de ad be ef` 只用 `lookahead` 查看开头的 `de ad`。若第一段改写为 `b1 23`，并且只输出 Ethernet 和第一段，输出尾部就是 `b1 23 de ad be ef`。没有任何报头被 `emit` 输出时，输出只包含 Parser 游标之后的字节。

V1Model 的 Deparser 接口没有独立的用户元数据参数。需要传送元数据时，可以在 Ingress 或 Egress 将选定值写入已初始化的有效报头，再由 Deparser 输出。报头格式、协议标识和长度由程序明确安排。

用 BMv2 文件端口核对本例时，按 `*_out.pcap` 记录中的原始字节比较。文件标记为 `LINKTYPE_NULL`，可用 `tcpdump -n -xx -r p1_out.pcap` 查看完整十六进制数据。文件端口直接保存输出字节，不补齐 Ethernet 最小帧长度，也不追加 FCS。见[文件端口的用法](./14-BMv2编译与运行.md#1463-bmv2-日志)和 [BMv2 写入 PCAP 的代码](https://github.com/p4lang/behavioral-model/blob/bdc839670cb057fbb6ebac3283a28118a274f14c/src/bm_sim/pcap_file.cpp#L308-L329)。

## 9.10 本章小结

检查 Deparser 时，要结合输出顺序、有效位、字段初始化和 Parser 游标位置，确定最终报文由哪些字节组成。协议标识、长度与校验和应与最终布局保持一致，相应修改按架构规定放在合适的处理块中。

## 9.11 下一步

[第 10 章](./10-架构与包.md)介绍架构怎样定义处理块接口、调度顺序和 extern 能力，以及如何用 Package 将程序装配到目标上。
