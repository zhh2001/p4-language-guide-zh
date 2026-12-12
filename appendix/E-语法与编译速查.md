# 附录 E · 语法与编译速查

## E.1 类型与位宽

| 写法 | 含义 |
| --- | --- |
| `bit<W>`、`int<W>` | W 位无符号整数和 W 位有符号整数，后者使用二进制补码 |
| `int` | 编译期使用的任意精度整数，如未注明宽度的整数字面量 `1` |
| `8w1`、`8s1` | 值为 1 的 `bit<8>` 和 `int<8>` 字面量 |
| `varbit<W>` | 长度可变的位串，最多 W 位 |
| `header` | 带有效位的报头，按声明顺序提取和输出字段 |
| `struct` | 按名称组织字段，结构体中的报头各有自己的有效位 |
| `header_union` | 一组互斥的报头，同一时刻最多一个成员有效 |
| `H[N]` | 容量为 N 的报头栈，N 在编译期确定，元素类型 H 可以是报头或报头联合体 |
| `typedef`、`type` | `typedef` 为已有类型起别名，`type` 定义与底层类型不同的新类型 |

两个 `bit<8>` 值相加，结果仍是 8 位。要保留进位，先扩宽操作数。下面三行可以写在控制块的 `apply` 中。

```p4
bit<8> value = 8w255;
bit<8> sum8 = value + 8w1;              // 0
bit<16> sum16 = (bit<16>)value + 16w1;  // 256
```

## E.2 解析与输出

| 写法 | 执行效果 |
| --- | --- |
| `pkt.extract(h)` | 提取定长报头。成功后 `h` 有效，游标移到报头末尾的下一位 |
| `pkt.extract(h, n)` | 提取含一个 `varbit` 字段的报头，`n` 为 `bit<32>`，表示可变字段本身的位数 |
| `pkt.extract(stack.next)` | 把定长报头读入栈的下一个位置，成功后推进解析索引 |
| `pkt.lookahead<T>()` | 按定长类型 T 读取游标处的数据，游标停在原处 |
| `pkt.advance(n)` | 让游标跳过 n 位，`n` 为 `bit<32>` |
| `transition select(...)` | 按书写顺序选取第一个匹配的分支，进入对应的解析状态 |
| `verify(ok, err)` | 在 Parser 中检查条件。若 `ok` 为假，记录 `err` 并转入 `reject` |
| `h.isValid()` | 读取报头的有效位 |
| `h.setValid()`、`h.setInvalid()` | 设置或清除有效位。新建报头时先设为有效，再填写各字段 |
| `out_pkt.emit(h)` | 将有效报头追加到输出报文，跳过无效报头 |

`pkt` 是 Parser 的 `packet_in` 参数，`out_pkt` 是 Deparser 的 `packet_out` 参数。BMv2 要求可变字段的提取位数和 `advance` 的跳过位数都是 8 的倍数。`extract`、`lookahead` 和 `advance` 检查剩余输入时，若位数不足，Parser 记录 `error.PacketTooShort`。可变长提取和报头栈的用法见[TCP 选项解析示例](../examples/tcp-options/README.md)。

## E.3 表与动作

| 写法 | 含义 |
| --- | --- |
| `exact` | 键值完全相等时匹配 |
| `lpm` | 匹配高位前缀。表中只有一个 `lpm` 键、其余键均为 `exact` 时，选择最长匹配前缀 |
| `ternary` | 比较掩码为 1 的位，多条表项匹配时按优先级选择。见[接口优先级对照](../docs/08-匹配动作表.md#881-控制平面接口的数值方向) |
| `default_action` | 查表未命中时执行的动作 |
| `if (tbl.apply().hit)` | 查表并执行动作，命中普通表项时进入分支 |
| `switch (tbl.apply().action_run)` | 按本次实际执行的动作选择分支，包括默认动作。`tbl.apply().action_run` 须作为 `switch` 的完整选择表达式 |

BMv2 后端会拒绝在同一条路径上重复应用同一张表。需要同时处理命中和未命中时，可用 `bool matched = tbl.apply().hit;` 保存结果，再判断 `matched` 或 `!matched`。见[表调用的结果](../docs/08-匹配动作表.md#89-表调用的结果)。

动作参数中，`in` 只读，`out` 在返回时写回，`inout` 先读入再写回。`actions` 列表绑定有方向的参数，表项或默认动作提供无方向参数的值。例如，L2 单播表项为 `forward(port)` 提供出端口，`dmac` 未命中时执行 `broadcast(1)` 设置多播组。[L2 交换机源码](../examples/02-l2-switch/l2_switch.p4)

`return` 结束当前函数、动作或控制块调用。`exit` 从执行处一直退出到最外层控制块。V1Model 中需要标记丢弃并立即退出 Ingress 时，可先调用 `mark_to_drop(sm)`，再执行 `exit;`。见[第 7.10 节](../docs/07-控制块与动作.md#710-exit-与-return)。

## E.4 为 BMv2 编译

在仓库根目录运行以下命令，检查并编译 L2 交换机。

```bash
p4c-bm2-ss --version
p4test --std p4-16 examples/02-l2-switch/l2_switch.p4

mkdir -p build/appendix-e
p4c-bm2-ss --std p4-16 --arch v1model \
    --p4runtime-files build/appendix-e/l2_switch.p4info.txtpb \
    -o build/appendix-e/l2_switch.json examples/02-l2-switch/l2_switch.p4
```

`p4test` 用于静态检查。`p4c-bm2-ss` 成功退出后，BMv2 加载 `-o` 生成的 JSON，P4Runtime 客户端使用本次生成的文本 P4Info。两份文件都包含目的 MAC 表 `MyIngress.dmac`，可用[示例 02 的单播与泛洪实验](../examples/02-l2-switch/README.md#自动验证)检验转发。

| 选项 | 用途 |
| --- | --- |
| `--std p4-16` | 选择 P4₁₆ 语言规则 |
| `--target bmv2 --arch v1model` | 通过通用 `p4c` 驱动选择 BMv2 的 V1Model 后端 |
| `-I 目录` | 增加预处理器的头文件搜索目录 |
| `-D NAME=VALUE` | 定义预处理宏 |
| `-M`、`-E` | 分别输出头文件依赖和预处理结果 |
| `--Werror` | 将编译警告视为错误 |

依赖路径和预处理命令的退出状态见[附录 A.9](A-核心库core.p4解析.md#a9-核对本机使用的源文件)和[附录 D.4.5](D-常见问题.md#d45-查看-p4c-的中间结果)。
