# 附录 E · 语法与编译速查

## E.1 类型与位宽

下表采用 P4<sub>16</sub> v1.2.5 的类型写法。

| 写法 | 含义 |
| --- | --- |
| `bit<W>`、`int<W>` | W 位无符号整数和 W 位有符号整数，后者使用二进制补码 |
| `varbit<W>` | 长度可变的位串，最多 W 位 |
| `header` | 带有效位的报头，按声明顺序提取和输出字段 |
| `struct` | 按名称组织字段，结构体中的报头各有自己的有效位 |
| `header_union` | 一组互斥的报头，同一时刻最多一个成员有效 |
| `H[N]` | 容量 N 在编译时确定，栈的元素类型 H 可以是报头或报头联合体 |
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
| `pkt.extract(h, n)` | 提取含一个 `varbit` 字段的报头，`n` 是可变字段本身的位数 |
| `pkt.extract(stack.next)` | 把定长报头读入栈的下一个位置，成功后推进解析索引 |
| `pkt.lookahead<T>()` | 按定长类型 T 读取游标处的数据，游标停在原处 |
| `pkt.advance(n)` | 让游标跳过 n 位 |
| `transition select(...)` | 按书写顺序选取第一个匹配的分支，进入对应的解析状态 |
| `verify(ok, err)` | 若 `ok` 为假，将解析错误设为 `err` 并转入 `reject` |
| `h.isValid()` | 读取报头的有效位 |
| `h.setValid()`、`h.setInvalid()` | 设置或清除有效位。新建报头时先设为有效，再填写各字段 |
| `out_pkt.emit(h)` | 将有效报头追加到输出报文，跳过无效报头 |

`pkt` 是 Parser 的 `packet_in` 参数，`out_pkt` 是 Deparser 的 `packet_out` 参数。可变长提取和报头栈的用法见[TCP 选项解析示例](../examples/tcp-options/README.md)。

## E.3 表与动作

| 写法 | 含义 |
| --- | --- |
| `exact` | 键值完全相等时匹配 |
| `lpm` | 在匹配的前缀中选择最长的一个 |
| `ternary` | 只比较掩码为 1 的位。多条表项匹配时按优先级选择 |
| `default_action` | 查表未命中时执行的动作 |
| `if (tbl.apply().hit)` | 查表并执行动作，命中普通表项时进入分支 |
| `switch (tbl.apply().action_run)` | 按本次实际执行的动作选择分支，包括未命中时执行的默认动作 |

动作参数中，`in` 只读，`out` 在返回时写回，`inout` 先读入再写回。表的 `actions` 列表绑定有方向的参数，无方向参数由表项或默认动作提供。例如，L2 交换机的单播表项为 `forward(port)` 提供出端口，未命中时 `dmac` 表执行默认动作 `broadcast(1)`，选择多播组 1。[L2 交换机源码](../examples/02-l2-switch/l2_switch.p4)

`return` 从当前函数、动作或控制块返回。Ingress 中的 `exit` 会结束本次 Ingress 控制调用链。要在 V1Model 中标记丢包，使用 `mark_to_drop`。

## E.4 为 BMv2 编译

在仓库根目录运行以下命令，检查并编译 L2 交换机。

```bash
p4c --version
p4test --std p4-16 examples/02-l2-switch/l2_switch.p4

mkdir -p build
p4c-bm2-ss --std p4-16 --target bmv2 --arch v1model \
    --p4runtime-files build/l2_switch.p4info.txtpb \
    -o build/l2_switch.json examples/02-l2-switch/l2_switch.p4
```

`p4test` 检查语法和类型。编译通过后，BMv2 从 `l2_switch.json` 加载流水线，控制器从 `l2_switch.p4info.txtpb` 读取表名、匹配键和动作参数。两份文件里都能查到目的 MAC 表 `MyIngress.dmac`。实际转发行为可用[示例 02 的单播与泛洪实验](../examples/02-l2-switch/README.md#自动验证)检查。
