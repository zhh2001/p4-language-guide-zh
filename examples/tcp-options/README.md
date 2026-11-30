# TCP 选项解析

本例用报头联合体表示不同种类的 TCP 选项，用报头栈保存出现顺序。代码结合 `lookahead`、固定和可变长度 `extract`、`advance` 及 `verify`，用于阅读子解析器的组织方式。类型与解析器基础见[第 5 章](../../docs/05-类型系统.md)和[第 6 章](../../docs/06-Parser解析器.md#6101-报头联合体栈与-tcp-选项)。

## 输入与输出

源码为 [tcp_options.p4](./tcp_options.p4)，提供 `Tcp_option_parser`，参数如下：

| 参数 | 含义 |
| --- | --- |
| `packet_in b` | 输入报文，调用时游标位于 TCP 选项区的起点 |
| `out Tcp_option_stack vec` | 最多保存 10 个选项，每个栈元素是一个报头联合体 |
| `in bit<32> optionsSizeInBytes` | 选项区字节数，须不大于 40 且为 4 的倍数 |

调用者先验证 TCP Data Offset 至少为 5，且声明的 TCP 报头未超出 IP 负载，再用 `((bit<32>)dataOffset - 5) * 4` 计算选项区长度。这里先扩宽再计算，保留完整的长度结果。

外层 Parser 通过 `Tcp_option_parser() parse_options;` 创建实例，再调用 `parse_options.apply(packet, options, options_size_bytes)`。传入的报头栈须采用 `Tcp_option_stack` 类型，选项区长度为零时直接结束解析。

## 支持的选项

| kind | 选项 | 总长度 |
| --- | --- | --- |
| 0 | End of Option List | 1 字节 |
| 1 | NOP | 1 字节 |
| 2 | MSS | 4 字节 |
| 3 | Window Scale | 3 字节 |
| 5 | SACK | `2 + 8 * 块数` 字节，本例接受 1~4 个块 |

选项格式依据 [RFC 9293](https://doi.org/10.17487/RFC9293)、[RFC 7323](https://doi.org/10.17487/RFC7323)和 [RFC 2018](https://doi.org/10.17487/RFC2018)。MSS 和 Window Scale 的长度字段计入 kind、length 两个字节，SACK 的每个块由两个 32 位边界组成。

## 长度与游标

解析器用 `remaining` 记录选项区剩余字节。`lookahead` 预读 kind，保持游标不变。`extract` 向 `vec.next` 中的选定成员填入数据，每次成功提取都推进一个栈位置。继续解析时，从 `remaining` 中扣减已读字节数。

SACK 的长度字段为 `bit<8>`。代码先检查长度为 10~34、去掉两个固定字节后为 8 的倍数，再计算 `((bit<32>)n - 2) * 8`，作为 `varbit` 字段的位数。

选项区最多 40 字节，栈容量为 10 个元素。End 和 NOP 各占一个元素，End 之后的填充通过 `advance` 跳过。12 字节的选项区若全由 NOP 组成，提取第 11 个 NOP 时仍会越界。

| 错误 | 触发条件 |
| --- | --- |
| `InvalidTcpOption` | 选项区长度不合约束、kind 不受支持、选项长度非法或超过声明的选项区剩余字节数 |
| `PacketTooShort` | 实际报文不足以完成当前的 `lookahead`、`extract` 或 `advance` |
| `StackOutOfBounds` | 提取选项时已占满 10 个栈位置 |

需要重新组装 TCP 报头时，应保留或重建填充，并核对 Data Offset 与 TCP 校验和。

## 语言检查

从仓库根目录执行，无需 sudo：

```bash
p4test --std p4-16 examples/tcp-options/check.p4
```

[check.p4](./check.p4)通过一个用于语言检查的 Package 实例化子解析器。`p4test` 检查类型、状态和提取表达式，接入具体架构后再通过目标后端检查联合体栈、`varbit` 和解析循环的支持范围。

在 `p4test` `1.2.5.10` 和 `1.2.5.17` 上通过语言检查。

## BMv2 报文验证

将子解析器接入 V1Model，用 p4c `1.2.5.10`、`1.2.5.17` 和 BMv2 `1.15.0-2bdd0b7b`、`1.15.8` 交叉验证。每种组合用 31 组报文核对 `parser_error`、各栈位置的成员有效位、已提取字段和后续载荷。输入覆盖空选项区、混合选项、1~4 个 SACK 块、End 后的填充、40 字节和 10 个元素的容量边界、非法长度和报文截断。四种组合结果一致。
