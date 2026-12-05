# 附录 A · 核心库 `core.p4` 解析

本附录按接口解释核心库的声明，说明类型约束、长度单位、解析错误和默认动作。

下文的接口声明以 [p4c 随附的 `core.p4`](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/p4include/core.p4) 为例。

## A.1 `core.p4` 是什么

`core.p4` 是 P4<sub>16</sub> 核心库，声明标准错误、基本匹配种类、`packet_in`、`packet_out`、`verify`、`NoAction` 和 `static_assert`。P4 程序需要包含核心库。

本教程的 V1Model 示例通常显式写出两个头文件。

```p4
#include <core.p4>
#include <v1model.p4>
```

`v1model.p4` 已包含 `core.p4`，只写第二行也能编译。两行都写时，包含保护宏 `_CORE_P4_` 让核心库只展开一次。使用 BMv2 的 `bmv2/psa.p4` 时，在程序中显式包含 `core.p4`。见 [`v1model.p4`](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/p4include/v1model.p4#L40-L43) 和 [`bmv2/psa.p4`](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/p4include/bmv2/psa.p4)。

V1Model 的 `V1Switch`、`standard_metadata_t`、`mark_to_drop` 和计数器等接口由 `v1model.p4` 提供。查看编译器实际使用的头文件路径，见 [A.9 节](#a9-核对本机使用的源文件)。

## A.2 标准错误

```p4
error {
    NoError,
    PacketTooShort,
    NoMatch,
    StackOutOfBounds,
    HeaderTooShort,
    ParserTimeout,
    ParserInvalidArgument
}
```

使用错误成员时写成 `error.PacketTooShort`。程序可用顶层 `error { ... }` 声明增加成员，每个错误名只能声明一次。成员的底层表示取决于目标。

| 错误 | 含义与边界 |
| ---- | ---- |
| `NoError` | 本次解析未记录错误 |
| `PacketTooShort` | 从当前游标开始，剩余数据不足以完成 `extract`、`lookahead` 或 `advance` |
| `NoMatch` | `select` 的键与所有标签均不匹配 |
| `StackOutOfBounds` | 报头栈解析索引已达到容量时访问 `next`，或解析索引为 0 时访问 `last` |
| `HeaderTooShort` | 可变长提取请求的宽度超过 `varbit` 字段的声明上限 |
| `ParserTimeout` | Parser 超过目标设定的解析时限 |
| `ParserInvalidArgument` | 解析操作的参数不满足实现要求，例如目标要求按字节对齐的长度 |

可变长提取同时违反多项条件时，BMv2 依次检查字节对齐、剩余输入和报头容量，报告最先失败的一项。见[可变宽度提取示例](../docs/06-Parser解析器.md#662-可变宽度-extracthdr-bits)。

实测 `simple_switch` 向已满报头栈的 `next` 提取时会记录 `StackOutOfBounds`。本节的 PSA 对照在使用报头栈时，生成的 JSON 引用了未声明的栈，`psa_switch` 加载时会报错。栈下标和 `last` 的边界另见[报头栈操作](../docs/05-类型系统.md#592-操作与边界)。

在这两个 BMv2 目标上，`select` 的其他标签都未匹配时，省略兜底分支或使用 `default: reject` 都会结束解析，后续控制块仍读到 `NoError`。需要报告 `NoMatch` 时，让兜底分支转到调用 `verify(false, error.NoMatch)` 的状态。见 [`select` 示例](../docs/06-Parser解析器.md#641-select-表达式)。

在 `simple_switch` 中，Ingress 和 Egress 的 `standard_metadata_t` 参数都通过 `parser_error` 提供入口 Parser 的结果。在 `psa_switch` 中，两侧控制块各自的输入元数据通过 `parser_error` 提供本侧 Parser 的结果。程序可检查该字段决定是否丢弃报文。见 [V1Model 与 PSA 对照](../docs/16-PSA与TNA简介.md#163-v1model-与-psa-对照)。

## A.3 匹配种类 `match_kind`

`core.p4` 声明了以下三种匹配种类。表键在表达式后写匹配种类，例如 `hdr.ipv4.dst : lpm;`。

```p4
match_kind {
    exact,
    ternary,
    lpm
}
```

| 名称 | 含义 |
| ---- | ---- |
| `exact` | 输入值与表项值相等 |
| `ternary` | 掩码中为 1 的位必须相等，其余位通配 |
| `lpm` | 匹配从最高位开始的连续前缀 |

新增匹配种类由架构声明，查表逻辑由目标实现。

V1Model 和 PSA 都声明了 `range`、`optional` 和 `selector`。`range` 匹配指定范围的值，包含上下界。`optional` 匹配一个精确值或通配整个字段。`selector` 用在绑定了动作选择器的表中，提供组内成员选择的输入。PSA 的范围表和三元表允许包含多个 `lpm` 键。

BMv2 每张表最多允许一个 `lpm` 键。`lpm` 单独使用或只与 `exact` 组合时，选择前缀最长的匹配表项。表含有 `ternary`、`range` 或 `optional` 键时，重叠表项按优先级选择。BMv2 JSON 将 `optional` 键表示为 `ternary`。见[表项优先级](../docs/08-匹配动作表.md#88-表项优先级)。

## A.4 输入对象 `packet_in`

```p4
extern packet_in {
    void extract<T>(out T hdr);
    void extract<T>(out T variableSizeHeader,
                    in bit<32> variableFieldSizeInBits);
    T lookahead<T>();
    void advance(in bit<32> sizeInBits);
    bit<32> length();
}
```

架构为 Parser 的每个 `packet_in` 参数提供独立实例，游标从输入报文的第一位开始。`extract` 只能在 Parser 中调用。

| 方法 | 类型与单位 | 成功后的效果 |
| ---- | ---------- | ------------ |
| `extract(h)` | `h` 为定长报头 | 读取报头并置为有效，按报头位宽推进游标 |
| `extract(h, bits)` | `h` 含恰好一个 `varbit` 字段，`bits` 为本次读入该字段的位数，类型为 `bit<32>` | 读取固定部分和可变部分并使报头有效，按实际读取的位数推进游标 |
| `lookahead<T>()` | `T` 为定长类型 | 从当前位置读取一个 `T` 值，游标保持原位。返回值中的报头有效 |
| `advance(bits)` | `bits` 为 `bit<32>`，单位为位 | 跳过指定的位数 |
| `length()` | 返回 `bit<32>`，单位为字节 | 返回本次 Parser 输入的报文总长度，游标保持原位 |

假设 `hdr.first` 和 `hdr.third` 都是只有一个 `bit<8> value` 字段的报头，`meta.peek` 为 `bit<8>`。Parser 依次预读、提取、跳过和再次提取。

```p4
meta.peek = packet.lookahead<bit<8>>();
packet.extract(hdr.first);
packet.advance(32w8);
packet.extract(hdr.third);
```

若输入为 `A1 B2 C3 D4`，`meta.peek` 与 `hdr.first.value` 都是 `0xA1`。`advance` 跳过 `B2`，随后 `extract` 把 `C3` 读入 `hdr.third`，游标停在 `D4` 之前。Deparser 依次输出 `hdr.first` 和 `hdr.third` 时，BMv2 将未解析的 `D4` 接到末尾，输出 `A1 C3 D4`。

可变长提取的第二个参数是 **`varbit` 字段的实际位数**。若 `hdr.variable` 含 `bit<16> kind` 和 `varbit<64> data`，`packet.extract(hdr.variable, 32w24)` 共读取 `16 + 24 = 40` 位。

`extract`、`lookahead` 和 `advance` 的剩余位数检查失败时，Parser 记录 `error.PacketTooShort` 并转入 `reject`。BMv2 对可变长提取和跳过先检查字节对齐，`bits` 不是 8 的倍数时报 `error.ParserInvalidArgument`。可变长提取通过对齐和剩余位数检查后，若 `bits` 超过 `varbit` 的声明上限，则报 `error.HeaderTooShort`。见 [可变宽度提取](../docs/06-Parser解析器.md#662-可变宽度-extracthdr-bits) 和 [`advance` 与跳过](../docs/06-Parser解析器.md#69-advance-与跳过)。

`length()` 的可用性取决于目标。`p4c-bm2-ss` 和 `p4c-bm2-psa` 都在编译时报告 `packet.length(): not supported`。处理 V1Model 的普通入站报文时，Parser 可从 `standard_metadata_t` 参数读取 `packet_length`，值为交给 BMv2 的报文字节数。见[长度、时间戳与队列](../docs/11-V1Model架构.md#1141-长度时间戳与队列)。

## A.5 输出对象 `packet_out`

```p4
extern packet_out {
    void emit<T>(in T hdr);
}
```

架构把 `packet_out` 传给负责反解析的控制块，并决定该控制块在报文处理流程中的位置。`emit` 按调用顺序把数据追加到输出报文。对同一个有效报头调用两次 `emit`，就输出两份。

| 实参类型 | 输出规则 |
| -------- | -------- |
| `header` | 有效时按字段声明顺序输出，`varbit` 按实际位宽输出。无效时跳过 |
| 报头栈 | 按索引从小到大输出，跳过无效元素 |
| `header_union` | 输出有效成员。所有成员都无效时跳过整个联合体 |
| `struct` | 各字段都须是表中所列类型，按声明顺序逐个递归输出 |

有效位只决定报头是否输出。若结构体同时保存报头和 `bit<W>`、`bool`、枚举或 `error` 等元数据，逐个传入要输出的报头。需要发送元数据时，先把值编码到有效报头的字段中。

在 BMv2 的普通转发路径上，反解析会把对应 Parser 最终游标之后的字节原样接在输出报头后。`extract` 读入和 `advance` 跳过的字节都属于 Parser 已消耗的数据。见 [9.9 节](../docs/09-Deparser反解析器.md#99-哪些数据会出现在输出中)。

在 BMv2 的 PSA 对照中，按固定索引提取的报头栈可以正常输出。联合体输出用例在 `p4c-bm2-psa` 编译时异常退出。

## A.6 空动作 `NoAction`

```p4
action NoAction() { }
```

`NoAction()` 由 `core.p4` 提供。直接调用或由表执行时，报头、元数据和已经设置的出端口或丢弃标记都保持原值。见 [`NoAction` 与 `mark_to_drop`](../docs/07-控制块与动作.md#77-noaction-与-mark_to_drop)。

省略 `default_action` 时，编译器将默认动作设为 `NoAction`，并在 `actions` 尚未列出它时补入该动作。显式设置 `default_action` 可以指定加载程序时安装的默认动作及其参数。

p4c 为自动补入 `actions` 的 `NoAction` 加上 `@defaultonly`。若要在源码的普通表项中使用 `NoAction`，就在 `actions` 中显式列出它。见 [p4c 补齐默认动作的实现](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/frontends/p4/createBuiltins.cpp#L119-L162)。

表执行 `NoAction` 时，`apply()` 仍会报告查表结果。

| 情况 | `hit` | `miss` | `action_run` |
| ---- | ----- | ------ | ------------ |
| 命中使用 `NoAction` 的表项 | `true` | `false` | `NoAction` |
| 未命中并执行默认动作 `NoAction` | `false` | `true` | `NoAction` |

要区分这两种情况，可以检查 `hit` 或 `miss`。见 [表调用的结果](../docs/08-匹配动作表.md#89-表调用的结果)。

## A.7 运行时检查 `verify`

```p4
extern void verify(in bool check, in error toSignal);
```

`verify` 只能在 Parser 中调用。条件为真时沿当前状态继续执行。条件为假时，Parser 记录第二个参数给出的错误，立即转到 `reject`，结束本次解析。第二个参数可用标准错误或程序声明的错误。

下面的 V1Model 示例要求 `hdr.msg.kind` 为 1。假设 `hdr.msg` 和 `hdr.detail` 是定长报头，`kind` 为 `bit<8>` 字段。在程序顶层声明错误。

```p4
error { UnexpectedKind }
```

在 Parser 中定义状态 `parse_msg`。

```p4
state parse_msg {
    packet.extract(hdr.msg);
    verify(hdr.msg.kind == 8w1, error.UnexpectedKind);
    packet.extract(hdr.detail);
    transition accept;
}
```

检查失败时，已提取的 `hdr.msg` 仍有效，当前状态在读取 `hdr.detail` 前结束。V1Model 的 Ingress 可读取 `standard_metadata_t` 参数的 `parser_error`，据此决定是否丢弃报文。见 [6.7 节](../docs/06-Parser解析器.md#67-verify-与解析错误)。

另一个用例在同一状态内分别于 `verify` 前后将同一个报头字段设为 `0xe1` 和 `0xe2`。p4c 为两个 BMv2 目标生成的 JSON 都只保留了后一次赋值，检查失败时读到的仍是提取时的字段值。

BMv2 的 PSA 后端在本例生成的 JSON 中未登记 `UnexpectedKind`。当 `verify` 触发这个自定义错误时，`psa_switch` 会异常退出。见 [V1Model 与 PSA 对照](../docs/16-PSA与TNA简介.md#163-v1model-与-psa-对照)。

## A.8 编译期检查 `static_assert`

```p4
extern bool static_assert(bool check, string message);
extern bool static_assert(bool check);
```

`static_assert` 在编译期求值。`check` 和 `message` 都是无方向参数，实参必须在编译期已知。条件为真时返回 `true`，为假时编译失败。两参数形式报告指定消息，单参数形式使用编译器的默认诊断。

下面检查 `SKIP_BITS` 是否为 8 的倍数。在程序顶层，将调用写在常量的初始化式中。将代码保存为 `align-check.p4`。

```p4
#include <core.p4>

const int SKIP_BITS = 8;
const bool SKIP_ALIGNED = static_assert(
    SKIP_BITS % 8 == 0, "SKIP_BITS must be byte-aligned");
```

用 `p4test` 执行前端检查。

```bash
p4test --std p4-16 --validate align-check.p4
```

`SKIP_BITS` 为 8 时通过。改为 7 后，同一命令报告 `SKIP_BITS must be byte-aligned`。改用单参数形式 `static_assert(SKIP_BITS % 8 == 0)` 时，条件失败会报告 `static_assert failed`。

若将本例的 `SKIP_ALIGNED` 作为第二个断言的条件，p4c 会报告 `Could not evaluate static_assert to a constant`。需要复用对齐条件时，可先将 `SKIP_BITS % 8 == 0` 保存为布尔常量，再用该常量作断言条件。

检查运行时的报文字段值时，Parser 可用 `verify`，Control 可用 `if`。用 `static_assert` 检查配置和报头位宽的示例见 [13.3 节](../docs/13-注解与高级特性.md#133-static_assert检查编译期条件)。

## A.9 核对本机使用的源文件

在仓库根目录检查 Hello P4。

```bash
p4test --std p4-16 -M examples/01-hello/hello.p4
p4test --std p4-16 --validate examples/01-hello/hello.p4
```

`-M` 输出供 `make` 使用的依赖规则。打开 `hello.o:` 后列出的 `core.p4` 和 `v1model.p4`，即可查看本次预处理找到的文件。实测缺少头文件时，`p4test -M` 会把预处理错误写到标准错误，退出码仍可能为 0。用 `--validate` 确认程序是否通过前端检查。

对于尖括号包含，`-I` 指定的目录按命令行顺序查找，其后是 `P4C_16_INCLUDE_PATH` 指定的目录和编译器的默认目录。把下面的 `/path/to/p4include` 换成要核对的头文件目录，再查看依赖中两份文件的路径。见 [p4c 的包含路径处理](https://github.com/p4lang/p4c/blob/8b6de3c579e717ee278c38041b868e9ef2345f5f/frontends/common/parser_options.cpp#L395-L421)。

```bash
p4test --std p4-16 -I /path/to/p4include -M examples/01-hello/hello.p4
```

核对某条构建命令时，用构建所用的编译器执行 `-M`，保留原来的包含路径和预处理宏。实测 `p4c-bm2-ss` 和 `p4c-bm2-psa` 都会列出依赖并返回 1。

## A.10 接口核对要点

| 现象 | 优先检查 | 对照 |
| ---- | -------- | ---- |
| 可变长提取的长度不对 | 核对 `extract(h, bits)` 的第二个参数。若已知报头总字节数，先换算成位，再减去定长部分的位数。 | [可变宽度提取](../docs/06-Parser解析器.md#662-可变宽度-extracthdr-bits) |
| 解析失败后仍有输出 | 在接收解析结果的控制块读取 `parser_error`。若策略要求丢弃，确认执行了丢弃分支，再检查后续逻辑是否覆盖丢弃设置。 | [解析错误分流](../docs/06-Parser解析器.md#67-verify-与解析错误) |
| `emit` 报类型错误 | 核对实参类型。若结构体混有标量字段，把元数据和报头分开，再逐个传入要输出的报头。 | [`emit` 的实参类型](../docs/09-Deparser反解析器.md#93-packet_outemit-的语义) |
| 表未命中后仍然转发 | 核对 `default_action` 和查表前设置的出端口。默认动作是 `NoAction` 时，已设置的出端口会保留。 | [空动作 `NoAction`](#a6-空动作-noaction) |
| 编译器拒绝 `static_assert` | 核对实参能否在编译期求值。顶层调用写在常量初始化式中，再用 `p4test --validate` 检查。 | [编译期检查 `static_assert`](#a8-编译期检查-static_assert) |
| 找不到 `core.p4` 或架构头文件 | 用 `-M` 查看依赖和预处理诊断，核对实际找到的文件和 `-I` 指定的目录。 | [核对本机使用的源文件](#a9-核对本机使用的源文件) |
| 前端检查通过，目标编译失败 | 查看目标编译器的首条错误。按诊断核对操作所在的处理块及目标支持的接口。 | [编译失败的定位](../docs/14-BMv2编译与运行.md#1422-编译失败的定位) |
| BMv2 加载 JSON 失败 | 确认交换机目标与 JSON 对应，再看启动日志。若日志提示某个对象未声明，按对象名核对 JSON 中的引用和定义。 | [BMv2 日志](../docs/14-BMv2编译与运行.md#1463-bmv2-日志) |

## A.11 相关章节

- 用 `extract` 读取报头，用 `verify` 检查 IPv4 字段，并在 Ingress 处理解析错误。见 [Ethernet、单层 VLAN 与 IPv4 选项解析](../docs/06-Parser解析器.md#614-完整示例ethernet单层-vlan-与-ipv4-选项)。
- 对照多字段查表、重叠表项的优先级和未命中时的默认动作。见 [可配置的 Ethernet 分类转发](../docs/08-匹配动作表.md#811-完整示例可配置的-ethernet-分类转发)。
- 通过报头有效位和 `emit` 控制 VLAN 标签的输出。见 [增加或移除最外层 VLAN](../docs/09-Deparser反解析器.md#96-完整示例增加或移除最外层-vlan)。
- 迁移程序时，核对可编程块、元数据和 extern 接口。见 [区分架构要求与目标限制](../docs/10-架构与包.md#107-区分架构要求与目标限制)。
- 在编译期检查配置范围和报头位宽。见 [`static_assert` 用法](../docs/13-注解与高级特性.md#133-static_assert检查编译期条件)。
