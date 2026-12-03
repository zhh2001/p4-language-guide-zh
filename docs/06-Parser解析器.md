# 06 · Parser 解析器

本章讨论 Parser 如何读取报文、选择解析路径和报告错误。

前半章的代码是片段，需要补齐类型、状态和架构接口。6.14 节给出可独立编译的完整 V1Model 程序。

## 6.1 Parser 是什么

Parser 用状态机描述怎样从输入报文中提取数据。它从 `start` 状态开始，按状态内的语句顺序执行，再转移到其他状态，直到到达 `accept` 或 `reject`。

```mermaid
flowchart TB
    A[start] --> B[提取 Ethernet]
    B -->|EtherType 为 IPv4| C[提取 IPv4]
    B -->|其他 EtherType| D[accept]
    B -->|数据不足| E[reject]
    C -->|提取和校验成功| D
    C -->|数据不足或校验失败| E
```

`accept` 和 `reject` 分别表示解析成功与失败。Parser 可以只提取所需报头，剩余负载保持未解析。报文后续转发或丢弃由架构与程序决定。

在 BMv2 的 V1Model 流水线中，Parser 把已记录的错误传给 `standard_metadata_t.parser_error`，报文随后进入 Ingress。程序可检查该字段并按需丢包，见 [6.7 节](#67-verify-与解析错误)和 [BMv2 的 Parser 说明](https://github.com/p4lang/behavioral-model/blob/2bdd0b7b2b2ae89faf2720f2158e9842bc6d2dd2/docs/simple_switch.md#restrictions-on-parser-code)。

## 6.2 Parser 的结构

一个 Parser 实现由参数、可选的构造参数、局部声明和状态组成：

```text
parser 名称(调用参数)(可选的构造参数) {
    局部常量、变量、extern/子解析器实例、value_set
    state start { ... }
    state parse_ipv4 { ... }
    ...
}
```

必须定义且只能定义一个 `start`。`accept`、`reject` 是隐含的终态，不能重新声明。状态名与 Parser 局部声明共享命名空间，不能重名。

状态内部可以声明局部变量、赋值、调用允许的方法或函数，也可以使用 `if` 和块语句。

## 6.3 声明语法

以下接口对应本教程的 V1Model。`headers`、`metadata` 由用户定义，`standard_metadata_t` 来自 `v1model.p4`：

```p4
parser MyParser(packet_in packet,
                out headers hdr,
                inout metadata meta,
                inout standard_metadata_t sm) {
    state start {
        packet.extract(hdr.ethernet);
        transition select(hdr.ethernet.etherType) {
            0x0800: parse_ipv4;
            default: accept;
        }
    }
    state parse_ipv4 {
        packet.extract(hdr.ipv4);
        transition accept;
    }
}
```

`packet_in` 由架构提供，不能由用户自行实例化。`hdr` 是 `out` 参数，调用开始时其中的报头有效位被初始化为无效，普通元数据字段并不因此自动清零。参数方向规则见 [4.8 节](./04-语法基础.md#48-参数方向修饰符)。

架构中的 `parser Parser<H, M>(...);` 用类型参数声明接口。上面的 `MyParser` 定义了解析状态，使用具体的报头和元数据类型。泛型子 Parser 的调用示例见 [13.4.4 节](./13-注解与高级特性.md#1344-泛型-parsercontrol-的实例化与调用)。

## 6.4 `transition` 语句

状态最后可以写一条 `transition`，目的地为状态名，或由 `select` 选择的状态：

```p4
state finish {
    transition accept;
}
state parse_next {
    transition parse_ipv4;
}
```

省略状态末尾的转移等价于 `transition reject;`，该转移只结束解析。`verify` 失败时还会记录指定的错误。

p4c 的 BMv2 后端对转到 `reject` 的写法给出警告，仍生成 JSON。实测显式写 `transition reject;` 或省略状态末尾转移时，Ingress 读到的 `parser_error` 都是 `NoError`。需要记录错误时，可用 `verify(false, 错误名)`。实测环境见 [1.2 节](./01-环境搭建.md#12-本章的验证环境)。

例如，先在顶层声明错误，再定义失败状态：

```p4
error { UnsupportedEtherType }
```

```p4
state unsupported_type {
    verify(false, error.UnsupportedEtherType);
    transition accept; // verify 必定失败，运行时不会执行到这里
}
```

### 6.4.1 `select` 表达式

```p4
transition select(hdr.ethernet.etherType) {
    0x0800: parse_ipv4;
    0x86DD: parse_ipv6;
    0x0806: parse_arp;
    default: unsupported_type;
}
```

冒号左边是匹配集合，右边是目的状态。P4<sub>16</sub> 的 `select` 按源码顺序检查标签，第一个匹配的标签决定转移。

例如，`bit<8>` 输入 `0x2A` 同时匹配精确值 `8w0x2A`、掩码 `8w0x0A &&& 8w0x0F` 和区间 `8w0x28 .. 8w0x2C`。调换这三个标签的顺序，就能改变该输入的去向。

所有标签均不匹配时，Parser 应以 `error.NoMatch` 结束解析。

在同一 BMv2 环境中，其他标签都未匹配时，省略兜底分支或使用 `default: reject`，Ingress 都会读到 `NoError`。如果未匹配应当报错，让 `default` 转到上例的 `unsupported_type`，或用 `verify(false, error.NoMatch)` 记录标准错误。如果按策略接受其他类型，直接写 `default: accept`。

`select` 可以根据固定位宽整数、`bool`、枚举及相应元组选择状态，也可结合 `lookahead`。本章使用编译期常量标签。需要控制平面更新匹配集合时，可使用目标支持的 Parser `value_set`，见 [第 13 章](./13-注解与高级特性.md)。

### 6.4.2 多字段联合选择

多个字段按元组共同匹配：

```p4
transition select(hdr.ipv4.ihl, hdr.ipv4.protocol) {
    (4w5, 8w6): parse_tcp;
    (4w5, 8w17): parse_udp;
    (_, _): accept;
}
```

元组中的每一项都须与对应字段匹配。若把 `(4w5, _)` 放在 `(4w5, 8w6)` 之前，输入 `(5, 6)` 会先走 `(4w5, _)` 的分支。实际解析 TCP/UDP 前还应处理 IPv4 选项和分片。非首片不能仅凭 `protocol` 字段就把当前负载当作传输层报头。

多键 `select` 同时使用报文字段和编译期常量时，p4c 的 BMv2 后端可能把常量以 `hexstr` 形式留在 JSON 的 `transition_key` 中，`simple_switch` 加载时会报 `Invalid entry in parse state key`。构造参数绑定的值、`const` 常量和字面量都能触发这个问题。匹配标签中的常量可以正常使用。[BMv2 对选择键的加载检查](https://github.com/p4lang/behavioral-model/blob/1.15.8/src/bm_sim/P4Objects.cpp#L1155-L1199)

把构造条件放在单独的状态中，下一状态再匹配报文字段。以 [第 9.6 节的 VLAN 示例](./09-Deparser反解析器.md#96-完整示例增加或移除最外层-vlan)为例，在 `MyParser` 的运行时参数后加上 `(bool parse_tag = true)`，并用下面两个状态替换原有的 `start`。

```p4
state start {
    packet.extract(hdr.ethernet);
    transition select(parse_tag) {
        true: check_ether_type;
        default: accept;
    }
}
state check_ether_type {
    transition select(hdr.ethernet.etherType) {
        0x8100: parse_vlan;
        default: accept;
    }
}
```

`MyParser()` 按默认值检查 EtherType，`MyParser(parse_tag = false)` 则在提取 Ethernet 后直接转到 `accept`。

## 6.5 标签集合的语法

### 6.5.1 单元素

`8w6: parse_tcp;` 匹配单个值。标签类型须与键相容。例如键为 `bit<8>` 时，无宽度字面量 `5` 可按上下文转换，已指定宽度的 `4w5` 须显式转换为 `(bit<8>)4w5`。多字段标签按对应位置检查类型。

### 6.5.2 全集

单独的 `default` 或 `_` 匹配任意输入。将它们置于其他标签前时，p4c 会警告后续项不可达。多字段标签中的 `_` 只表示对应字段可取任意值。例如 `(4w5, _)` 要求第一项为 5，`(_, _)` 则允许两个字段取任意值。

BMv2 实测中，若把 `(_, _)`、全零掩码（如 `8w0 &&& 8w0`）或覆盖所有取值的区间（如 `8w0 .. 8w255`）放在前面，后面的精确项仍可获选。这些标签被 p4c 编译为 JSON 的 `default` 转移，BMv2 会先尝试其他匹配，再走默认分支。定义兜底分支时，可用单独的 `default` 或 `_` 放在最后。[BMv2 的匹配实现](https://github.com/p4lang/behavioral-model/blob/1.15.8/src/bm_sim/parser.cpp#L980-L995)

### 6.5.3 掩码 `&&&`

`value &&& mask` 描述满足 `(输入 & mask) == (value & mask)` 的值。掩码位为 0 的位置不参与比较。

例如，`8w0x0A &&& 8w0x0F` 匹配低四位为 `1010` 的 16 个值。对 16 位端口字段，下列分支匹配 0~1023：

```p4
transition select(hdr.tcp.dstPort) {
    16w0 &&& 16w0xFC00: well_known_port;
    default: other_port;
}
```

### 6.5.4 区间 `..`

区间包含两个端点。`8w5 .. 8w8` 表示 5、6、7、8，结束值小于开始值时表示空集。

`int<4>` 只能表示 −8~7。若写成 `4s5 .. 4s8`，p4c 会警告 `4s8` 超出范围，并将它按补码解释成 −8，得到空区间。

## 6.6 `extract` 方法

`core.p4` 为 `packet_in` 声明了以下主要方法：

| 方法                 | 作用及单位                                             |
| -------------------- | ------------------------------------------------------ |
| `extract(hdr)`       | 提取一个定长报头，成功后推进游标                       |
| `extract(hdr, bits)` | 提取含一个 `varbit` 字段的报头，第二参数是该字段的位数 |
| `lookahead<T>()`     | 查看当前位置的定长数据，不推进游标                     |
| `advance(bits)`      | 按位数推进游标，不保存数据                             |
| `length()`           | 返回输入报文总长度，单位为字节                         |

`length()` 并非所有架构都支持。程序开始处理报文时，某些目标可能尚未收到完整报文，无法提供这个值。

### 6.6.1 固定宽度 `extract(hdr)`

单参数 `extract` 的目的对象必须是定长报头，不能直接提取到 `bit<W>` 或普通结构体。

```p4
state parse_ethernet {
    packet.extract(hdr.ethernet);
    transition accept;
}
```

成功时会按字段声明顺序提取数据，使报头有效，并把输入游标推进报头长度所对应的位数。例如，14 字节的以太网报头消耗 112 位。整数字段最先读入的位成为该字段的最高有效位，报头有效位不从报文中读取。

剩余数据不足时，操作以 `error.PacketTooShort` 失败，当前解析路径的后续语句不再执行。错误分流见 6.7 节。

### 6.6.2 可变宽度 `extract(hdr, bits)`

目的报头必须包含恰好一个 `varbit` 字段，长度参数类型为 `bit<32>`，表示**可变长字段本身**的位数，不包含报头的固定部分。

```p4
header Variable_h {
    bit<16> kind;
    varbit<64> data;
}
```

若 `hdr.variable` 为这个类型，`packet.extract(hdr.variable, 32w24)` 总共读取 `16 + 24 = 40` 位。第二个参数为 0 时只读取 16 位的定长部分。提取成功后，报头变为有效，游标前进实际读取的位数。

目标可要求可变字段按字节对齐。对齐检查通过后，先检查剩余输入，再检查报头容量。

对尚未提取的报头，BMv2 依次检查以下条件，任一检查失败即结束解析。

1. `bits` 必须是 8 的倍数，否则报 `error.ParserInvalidArgument`。
2. 输入剩余位数必须够读定长部分和 `bits` 位，否则报 `error.PacketTooShort`。
3. `bits` 不能超过 `varbit` 的声明宽度，否则报 `error.HeaderTooShort`。

例如，上例请求提取 72 位的可变部分，连同定长部分共需 11 字节。剩余 10 字节时报 `PacketTooShort`，有 11 字节时报 `HeaderTooShort`。检查失败时，本次提取不推进游标，尚未提取的目的报头保持无效，先前提取的其他报头仍有效。[BMv2 的可变长提取实现](https://github.com/p4lang/behavioral-model/blob/1.15.8/src/bm_sim/parser.cpp#L226-L249)

同一报文中再次向同一报头提取时，BMv2 会把上次提取的可变字段长度也计入这次检查。实测上例先提取 8 位，再请求 64 位，即使剩余输入足够也会报 `HeaderTooShort`。需要提取两份数据时，可使用两个报头变量分别保存。

IPv4 可以把固定的 20 字节部分与选项分成两个报头。以下片段假设 `hdr.ipv4` 是固定部分，`hdr.options` 包含一个 `varbit<320>` 字段，自定义错误已声明：

```p4
state parse_ipv4 {
    packet.extract(hdr.ipv4);
    verify(hdr.ipv4.version == 4, error.IPv4BadVersion);
    verify(hdr.ipv4.ihl >= 5, error.IPv4InvalidIhl);
    transition select(hdr.ipv4.ihl) {
        5: accept;
        default: parse_options;
    }
}
state parse_options {
    packet.extract(hdr.options, ((bit<32>)hdr.ipv4.ihl - 5) << 5);
    transition accept;
}
```

IHL 以 32 位字为单位，合法最小值为 5。选项长度为 `(IHL - 5) × 32` 位，最大为 320 位。先校验下界，再扩宽计算，可避免无符号下溢或窄位宽运算截断。IHL、Total Length 和分片字段的定义见 [RFC 791 第 3.1 节](https://www.rfc-editor.org/rfc/rfc791.html#section-3.1)。

## 6.7 `verify` 与解析错误

`verify(条件, 错误)` 是核心库提供的特殊 extern 函数调用，只能用于 Parser。条件为真时继续执行，为假时立即记录错误并结束当前解析路径，不再执行状态内剩余语句。

错误名需要已有声明：

```p4
error { IPv4BadVersion, IPv4InvalidIhl }
```

```p4
verify(hdr.ipv4.version == 4, error.IPv4BadVersion);
verify(hdr.ipv4.ihl >= 5, error.IPv4InvalidIhl);
```

语言定义解析错误的产生，架构定义如何把错误交给后续处理。在 V1Model 中，应在 Ingress 使用实际参数名访问 `parser_error`。例如，假设参数名为 `sm`：

```p4
if (sm.parser_error != error.NoError) {
    mark_to_drop(sm);
    exit;
}
```

`mark_to_drop` 来自 V1Model，`exit` 结束当前控制处理，防止后面的端口赋值覆盖丢包决定。如果 Ethernet 已提取成功，后续 `verify` 失败，Ingress 会同时看到有效的 Ethernet 报头和 `verify` 指定的错误。

这段判断只丢弃已记录解析错误的报文。要按 `select` 未匹配的结果丢包，先在 Parser 的兜底分支记录错误，见 [6.4.1 节](#641-select-表达式)。

| 错误                    | 常见原因                                                                                    |
| ----------------------- | ------------------------------------------------------------------------------------------- |
| `PacketTooShort`        | `extract`、`lookahead` 或 `advance` 所需数据超出输入报文                                    |
| `NoMatch`               | `select` 未匹配时应报告的错误，BMv2 中可通过 `verify` 显式记录                             |
| `StackOutOfBounds`      | 报头栈 `next`/`last` 越界，BMv2 的行为见 [5.9.2 节](./05-类型系统.md#592-操作与边界)        |
| `HeaderTooShort`        | 可变长提取超过报头声明容量，见 [6.6.2 节](#662-可变宽度-extracthdr-bits)                    |
| `ParserInvalidArgument` | 解析操作参数不满足目标要求                                                                  |
| 用户声明的错误          | `verify` 条件失败                                                                           |

V1Model 的 `verify_checksum` 通过 `checksum_error` 报告校验和检查结果，与 `parser_error` 分别处理。

## 6.8 `lookahead`

`packet.lookahead<T>()` 从当前游标读取一个 `T` 类型的定长值，游标保持原位。剩余数据不足时，当前解析路径以 `error.PacketTooShort` 结束。

假设 `Byte_h` 含一个 `bit<8>` 字段 `value`，下面的两次读取从同一位置开始：

```p4
bit<8> peeked = packet.lookahead<bit<8>>();
packet.extract(hdr.byte);
```

如果两步都成功，`peeked` 与 `hdr.byte.value` 相同，只有 `extract` 把游标推进 8 位。若 `lookahead` 返回的值包含报头，成功返回的报头是有效的。

在 BMv2 上，如果输入从 `AB CD` 开始，`lookahead<bit<4>>()` 读到 `0xA`，`lookahead<bit<12>>()` 读到 `0xABC`。以总宽度仅为 4 位的报头作为类型参数时，BMv2 后端会在编译阶段拒绝。报头的对齐要求见 [9.8 节](./09-Deparser反解析器.md#98-位宽字节对齐与-varbit)。

解析 TCP 选项时，可以先查看 kind，再转移到对应状态：

```p4
transition select(packet.lookahead<bit<8>>()) {
    0: option_end;
    1: option_nop;
    2: option_mss;
    default: option_other;
}
```

`select` 先求预读值，再匹配标签。预读失败时，Parser 在匹配前结束解析，即使写了 `default` 也不会执行该分支。解析 TCP 选项时，还需依据数据偏移界定选项区域，检查选项长度，并在继续循环的路径上用 `extract` 或 `advance` 消耗输入。

## 6.9 `advance` 与跳过

`packet.advance(bits)` 跳过 `bits` 位，`bits` 的类型为 `bit<32>`。例如，`packet.advance(32)` 跳过 4 字节，`packet.advance(0)` 保持游标原位。

BMv2 支持在运行时计算跳过的位数。它先检查字节对齐，位数不是 8 的倍数时报告 `error.ParserInvalidArgument`。通过对齐检查后，若剩余输入不足则报告 `error.PacketTooShort`。两种错误都会结束当前解析路径，失败的 `advance` 不推进游标。[BMv2 的 `advance` 实现](https://github.com/p4lang/behavioral-model/blob/1.15.8/src/bm_sim/parser.cpp#L419-L480)

另一种写法是向 `_` 提取，类型参数指定要跳过的定长报头。

```p4
header Skip32_h {
    bit<32> data;
}
```

在 Parser 状态中：

```p4
packet.extract<Skip32_h>(_);
```

`packet.extract<Skip32_h>(_)` 与 `packet.advance(32)` 都跳过 4 字节。若将类型参数写成 `bit<32>`，BMv2 后端会拒绝编译。

跳过的数据既未保存为报头，又已离开未解析负载区，在 BMv2 中不会自动出现在 Deparser 输出中。需要保留的内容应提取到有名字的报头，再通过 `emit` 输出。

## 6.10 报头栈解析

`hs.next` 引用下一解析位置，成功向它提取后索引加 1。`hs.last` 只读地访问 `nextIndex - 1` 对应的位置。下面在成功提取后读取 `last`，最多解析三个 MPLS 标签，读到 BOS 为 1 时结束解析。

```p4
header Mpls_h {
    bit<20> label;
    bit<3> tc;
    bit<1> bos;
    bit<8> ttl;
}
struct MplsHeaders {
    Mpls_h[3] labels;
}
parser ParseMpls(packet_in packet, out MplsHeaders hdr) {
    state start {
        transition parse_label;
    }
    state parse_label {
        packet.extract(hdr.labels.next);
        transition select(hdr.labels.last.bos) {
            0: parse_label;
            1: accept;
        }
    }
}
```

调用这个子解析器前，游标应已位于第一个 MPLS 标签。第三个标签的 BOS 为 0 时，状态会再次尝试访问 `next`，此时已超出容量，产生 `StackOutOfBounds`。

BOS 为 1 表示标签栈到此结束，后续协议须根据标签语义和部署约定等确定，见 [RFC 3032 第 2.2 节](https://www.rfc-editor.org/rfc/rfc3032.html#section-2.2)。

这里的状态回边构成 Parser 循环。目标可以限制状态访问次数、要求循环能展开，或拒绝无法证明推进的循环。达到目标解析时间限制时，架构可按规则报告 `ParserTimeout`。

### 6.10.1 报头联合体栈与 TCP 选项

不同长度的 TCP 选项可以分别声明为报头，再组合成 `header_union`，用报头栈记录出现顺序。[TCP 选项子解析器](../examples/tcp-options/README.md)将 `lookahead`、`extract`、`advance` 和长度检查组合在一起。

调用前，游标位于选项区起点，调用者已校验 TCP Data Offset，并传入选项区的字节数。解析器根据 kind 选择成员，从同一个栈的 `next` 位置提取。提取成功后索引加 1，继续解析时扣减已读字节数，遇到 End 则跳过剩余填充。SACK 的可变部分按 `(长度字段 - 2) * 8` 计算位数，先把长度字段扩宽为 `bit<32>` 再运算。

示例接收 End、NOP、MSS、Window Scale 和 SACK，选项区最多 40 字节，栈最多保存 10 个选项。完整代码、错误条件和报文验证结果见示例目录。

## 6.11 子解析器（Sub-parser）

Parser 可以实例化另一个 Parser，并在状态中调用其 `apply`。下面假设 `IPv4_h` 为已定义的固定 IPv4 报头，错误名也已声明：

```p4
parser ParseIPv4(packet_in packet, out IPv4_h ipv4) {
    state start {
        packet.extract(ipv4);
        verify(ipv4.version == 4, error.IPv4BadVersion);
        transition accept;
    }
}
parser Outer(packet_in packet, out IPv4_h ipv4) {
    ParseIPv4() inner;
    state start {
        inner.apply(packet, ipv4);
        transition accept;
    }
}
```

调用 `Outer` 前，游标应已位于 IPv4 报头。`packet_in` 按引用传递，两个 Parser 共用同一个游标。子解析器成功提取 IPv4 报头后，外层从该报头之后继续读取。

子解析器到达 `accept` 后，`out` 和 `inout` 参数写回实参，调用者从 `apply` 后继续执行。子解析器到达 `reject` 时，调用者也转到 `reject`，`apply` 后的语句不再执行。Parser 禁止直接或间接递归调用。见本教程[第 4.8 节](./04-语法基础.md#48-参数方向修饰符)。

进入子解析器时，`out` 报头形参初始化为无效，`inout` 报头形参带入实参的内容和有效位。需要子解析器修改已经提取的报头时，可使用 `inout`。

在 BMv2 上实测，若上例的 `extract` 成功，`verify` 随后因版本错误失败，Ingress 仍能看到有效的 `ipv4`，同时收到 `IPv4BadVersion`。若输入不足以提取 IPv4 报头，`ipv4` 保持无效，Ingress 收到 `PacketTooShort`。

失败时的可见结果与参数传递方式有关。把同一报头传给子解析器的两个 `out` 参数时，实测 p4c 先提取到两个临时报头，成功返回后才写回实参。若中途 `verify` 失败，临时报头没有写回，游标停在已提取的字节之后。

Ingress 应检查 `parser_error` 处理已记录的解析错误。BMv2 实测中，子解析器显式转到 `reject` 或 `select` 没有匹配项时，外层也会停止解析，但 Ingress 读到 `NoError`。需要让 Ingress 识别这类失败时，按 [6.4 节](#64-transition-语句)使用 `verify` 记录错误。

## 6.12 Parser 里的局部变量与实例

状态前可以声明常量、局部变量、Parser `value_set`，以及架构允许的 extern 或子解析器实例。不能在 Parser 内实例化 Control。

```p4
parser CountBytes(packet_in packet, out bit<8> count) {
    bit<8> parsed = 0;
    state start {
        packet.advance(8);
        parsed = parsed + 1;
        count = parsed;
        transition accept;
    }
}
```

上例中的 `parsed` 在每次调用时初始化为 0，成功调用后输出 1。状态内声明的名字只在相应块内可见。跨调用保存状态需要相应的 extern，其可用位置由接口和架构规定。

`Checksum16` 是架构提供的 extern，不属于 `core.p4`。[VSS 参考示例](../examples/vss/README.md#解析与校验和)中的对象提供 `clear`、`update`、`remove` 和无参数的 `get()`。本机 V1Model 保留的旧接口是已弃用的 `Checksum16.get(data)`。本教程的 V1Model 程序在相应校验和控制块中使用 `verify_checksum`、`update_checksum`，见 [12.8 节](./12-外部对象Extern.md#128-校验和接口)。

## 6.13 可用操作与限制

| 操作                   | 语言与目标规则                                          |
| ---------------------- | ------------------------------------------------------- |
| 状态转移形成循环       | 语言允许，需满足目标的循环和资源限制                    |
| 递归调用 Parser        | 不允许                                                  |
| 调用表、Control 或动作 | 不能在 Parser 中调用                                    |
| `return`、`exit`       | 不能在 Parser 中使用                                    |
| 赋值、整数运算、`if`   | 语言允许，具体运算和复杂度受目标限制                    |
| 普通 `switch`          | P4<sub>16</sub> v1.2.5 中用于 Control，Parser 通过状态转移选择分支 |
| 调用 extern 或函数     | 须符合语言调用规则，以及目标对该接口的限制              |

## 6.14 完整示例：Ethernet、单层 VLAN 与 IPv4 选项

下面是完整的 V1Model 程序，可以保存为 `parser-demo.p4`。它识别普通 Ethernet、至多一层 TPID 为 `0x8100` 的 VLAN，以及 IPv4 固定报头和选项。未知 EtherType 按本例策略结束解析。Ingress 丢弃有解析错误的报文，其余报文从原入端口原样发回，便于检查提取与重组是否一致。

```p4
#include <core.p4>
#include <v1model.p4>

error { IPv4BadVersion, IPv4InvalidIhl, IPv4InvalidTotalLength }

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
header ipv4_options_t {
    varbit<320> data;
}
struct headers {
    ethernet_t ethernet;
    vlan_t vlan;
    ipv4_t ipv4;
    ipv4_options_t options;
}
struct metadata { }

parser MyParser(packet_in packet,
                out headers hdr,
                inout metadata meta,
                inout standard_metadata_t sm) {
    state start {
        packet.extract(hdr.ethernet);
        transition select(hdr.ethernet.etherType) {
            0x8100: parse_vlan;
            0x0800: parse_ipv4;
            default: accept;
        }
    }
    state parse_vlan {
        packet.extract(hdr.vlan);
        transition select(hdr.vlan.etherType) {
            0x0800: parse_ipv4;
            default: accept;
        }
    }
    state parse_ipv4 {
        packet.extract(hdr.ipv4);
        verify(hdr.ipv4.version == 4, error.IPv4BadVersion);
        verify(hdr.ipv4.ihl >= 5, error.IPv4InvalidIhl);
        verify(hdr.ipv4.totalLen >= ((bit<16>)hdr.ipv4.ihl << 2),
               error.IPv4InvalidTotalLength);
        transition select(hdr.ipv4.ihl) {
            5: accept;
            default: parse_options;
        }
    }
    state parse_options {
        packet.extract(hdr.options, ((bit<32>)hdr.ipv4.ihl - 5) << 5);
        transition accept;
    }
}

control MyVerifyChecksum(inout headers hdr, inout metadata meta) {
    apply { }
}
control MyIngress(inout headers hdr, inout metadata meta,
                  inout standard_metadata_t sm) {
    apply {
        if (sm.parser_error != error.NoError) {
            mark_to_drop(sm);
            exit;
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
        packet.emit(hdr.ipv4);
        packet.emit(hdr.options);
    }
}

V1Switch(MyParser(), MyVerifyChecksum(), MyIngress(), MyEgress(),
         MyComputeChecksum(), MyDeparser()) main;
```

从保存文件的目录编译：

```bash
p4test --std p4-16 parser-demo.p4
p4c-bm2-ss --std p4-16 --arch v1model -o parser-demo.json parser-demo.p4
```

本例校验 IPv4 版本、IHL 下界及 `totalLen` 不小于报头长度，所需报头数据是否足够由 `extract` 检查。校验和控制块留空，IPv4 校验和保持原值。TCP/UDP 和 IP 负载保持未解析，`totalLen` 不用于检查或裁剪这部分数据，以太网填充也随尾部负载保留。

Deparser 按 Ethernet、VLAN、IPv4 和选项的顺序输出有效报头，BMv2 再附上尚未解析的负载。因此，提取出的选项需要对应的 `emit` 才能保留在输出中。

可用以下情况检查行为：

| 输入                                               | 预期                           |
| -------------------------------------------------- | ------------------------------ |
| 普通 IPv4、单层 VLAN + IPv4                        | 原端口返回，内容不变           |
| IHL 为 6 或 15，选项字节完整                       | 选项及负载均保留               |
| 未识别的 EtherType                                 | 按本例策略保留其负载并返回     |
| IPv4 版本错误、IHL 小于 5、`totalLen` 小于报头长度 | 记录自定义错误，Ingress 丢弃   |
| Ethernet、VLAN、IPv4 固定部分或所需选项被截断      | `PacketTooShort`，Ingress 丢弃 |

## 6.15 本章小结

Parser 操作同时影响输入游标、报头有效性和错误状态。阅读或修改程序时，应检查每条路径消耗多少位、何时结束，以及失败后哪些语句不会继续执行。解析结束后，由架构与控制块接着处理报文。

## 6.16 下一步

[第 7 章](./07-控制块与动作.md)介绍控制块与动作，继续讨论解析之后怎样检查元数据、组织处理流程和选择报文去向。
