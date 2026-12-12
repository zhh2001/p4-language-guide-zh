# 附录 D · 常见问题与调试技巧

命令从仓库根目录运行。示例使用 V1Model 的 `simple_switch` 和 `simple_switch_grpc`，接口名、端口和 Python 解释器按实际拓扑替换。环境检查见[第 1 章](../docs/01-环境搭建.md)。

## D.1 编译期

### D.1.1 找不到 `core.p4` 或 `v1model.p4`

先确认调用的是哪一套编译器：

```bash
command -v p4c-bm2-ss
p4c-bm2-ss --version
```

已安装 `p4lang-p4c` 软件包时，可查该包记录的头文件路径：

```bash
dpkg -L p4lang-p4c | grep -E '/(core|v1model)\.p4$'
```

若编译失败，先按诊断检查对应文件是否存在。源码安装的头文件通常位于 `/usr/local/share/p4c/p4include/`。确认目录与编译器和程序采用的架构配套后，再用 `-I` 补上搜索路径：

```bash
mkdir -p build/appendix-d
p4c-bm2-ss --std p4-16 -I /usr/local/share/p4c/p4include \
    -o build/appendix-d/hello.json examples/01-hello/hello.p4
```

要核对预处理器实际选中的头文件，可用 `-M` 查看依赖路径。命令及实测退出状态见[附录 A.9](A-核心库core.p4解析.md#a9-核对本机使用的源文件)。

### D.1.2 `verify` 无法调用

核心库的 `verify` 接受布尔条件和 `error` 值，在 Parser 中调用。条件为假时记录指定错误并结束解析。若诊断为 `may only be invoked in parsers`，先检查调用位置。

V1Model 在 `VerifyChecksum` 中调用 `verify_checksum`，通过 `checksum_error` 报告校验和错误。Parser 记录的错误通过 `parser_error` 传给 Ingress。需要丢包时，检查[丢弃标记与控制流](#d22-日志出现-egress_spec--511)。

### D.1.3 实参不是左值

`out` 和 `inout` 参数需要写回结果，实参须为可写左值。不需要的 `out` 结果可以用 `_` 丢弃。例如下面的控制块在包含核心库后可通过语言检查：

```p4
control C(out bit<8> result) {
    action f(out bit<8> y) { y = 7; }
    apply {
        f(y = result);
    }
}
```

`f(y = result)` 用命名实参指定写回位置，`f(y = _)` 丢弃结果。若写成 `f(y = 0)`，编译器会报告 `must be a left-value`。变量、可写字段和合法切片可作为写回位置，类型须与形参匹配。

### D.1.4 编译时的类型、位宽不匹配

根据诊断位置比较实参与形参、赋值两端或运算两侧的类型，再按语言的转换规则统一位宽。显式转换到较窄的类型时，需检查高位截断是否符合预期。

`.p4` 源码的类型错误见[第 5 章](../docs/05-类型系统.md)。若编译已通过，出错的是 P4Runtime 下发的值，则用已部署程序对应的 P4Info 核对[字节串编码](#d34-bit9-是否必须编码成两字节)。

### D.1.5 语言检查通过，目标后端仍报错

用同一份源码和头文件分别运行 `p4test` 和目标编译器。`p4test` 通过后，若 `p4c-bm2-ss` 仍报告 `unsupported`，从诊断指出的操作或接口查起。

例如，V1Model 的 `VerifyChecksum` 中的普通赋值可以通过语言检查。BMv2 后端在这个块中只接受校验和验证调用，见[编译失败的定位](../docs/14-BMv2编译与运行.md#1422-编译失败的定位)。硬件目标的资源错误可进一步查编译报告中的流水线放置、PHV 和存储分配。

## D.2 运行期：BMv2

### D.2.1 发包后没有看到交换机处理

从发包端沿入口路径检查：

1. 发包程序是否运行在拥有该接口的网络命名空间中。
2. Linux 接口是否存在、启用，是否与 BMv2 的 `-i 端口号@接口名` 绑定一致。
3. 交换机是否成功加载本次编译的 JSON，进程是否仍在运行。
4. 入口抓包是否真的看到了预期帧，其长度和封装是否符合 Parser。

以下命令使用[第 14 章手工拓扑](../docs/14-BMv2编译与运行.md#1441-手工创建-namespace-与-veth)的交换机侧接口 `p14s1`。P4Net 拓扑中，对应接口为 `s1-eth1`。

```bash
ip -br link
ip -s link show dev p14s1
sudo ethtool -k p14s1
```

BMv2 `simple_switch` **可以使用端口 0**。本教程 V1Model 的端口字段为 9 位，普通转发端口须有实际接口绑定，并避开已配置的丢弃端口和 CPU 端口。

校验和卸载以及 GRO/GSO/TSO 可能影响抓包所见的校验和、长度和分段。先用 `ethtool -k` 查看状态，再按实验需要调整。发送侧抓包显示校验和未完成时，可结合接收侧抓包核对实际到达的字节。

### D.2.2 日志出现 `egress_spec = 511`

`simple_switch` 的默认丢弃端口是 511。可以在启动命令末尾追加目标参数，例如 `-- --drop-port 509`。`mark_to_drop` 将 `egress_spec` 设为当前丢弃值并清除 `mcast_grp`，后续语句继续执行。

沿后续动作追踪到阶段结束，重点检查：

- 后续代码重新赋值 `egress_spec` 或 `mcast_grp`，可能改变处理结果。
- 将 `egress_spec` 设为 0 会选择端口 0。
- 请求克隆、重提交或多播时，还要按相应路径追踪副本。

调用 `mark_to_drop` 后再设置已绑定的普通出端口，报文可以继续转发。把丢弃端口改为 509 后，已绑定的端口 511 可用于普通转发。多种请求的优先顺序见[第 11.5.8 节](../docs/11-V1Model架构.md#1158-多种请求同时出现时)。

### D.2.3 CLI 找不到表或动作

先确认 Thrift 端口连接的是预期交换机，再检查实际加载的表。以仓库 L2 示例为例，先运行并保留拓扑：

```bash
sudo bash examples/02-l2-switch/run.sh --keep
```

然后在另一终端连接脚本打印的 Thrift 端口。默认端口为 9090：

```bash
simple_switch_CLI --thrift-port 9090
```

在 CLI 中列出表、查看键与候选动作，再读回表项：

```text
show_tables
table_info MyIngress.dmac
table_dump MyIngress.dmac
```

CLI 接受完全限定名和唯一名称后缀，例如 `MyIngress.dmac` 和无歧义时的 `dmac`。如果 `show_tables` 没有列出目标表，回查实例加载的 JSON，并确认程序实际应用了该表。用完后回到运行 `run.sh --keep` 的终端，按 Ctrl+C 停止并清理拓扑。

### D.2.4 修改 IPv4 字段后校验和不正确

先看实际输出字节，再依次检查更新条件、字段列表、字段顺序及最终报头长度。IPv4 校验和覆盖 IPv4 报头。带选项时不能只计算固定的 20 字节部分，见 [RFC 791 §3.1](https://www.rfc-editor.org/rfc/rfc791.html#section-3.1)。

下面沿用仓库[路由器示例](../examples/03-ipv4-router/router.p4)的字段名，计算 `version = 4`、`ihl = 5` 的固定 IPv4 报头校验和。其他格式需在前面的处理块中丢弃，或补齐其解析与校验和计算：

```p4
control MyComputeChecksum(inout headers hdr, inout metadata meta) {
    apply {
        update_checksum(
            hdr.ipv4.isValid() && hdr.ipv4.version == 4 && hdr.ipv4.ihl == 5,
            { hdr.ipv4.version, hdr.ipv4.ihl, hdr.ipv4.diffserv,
              hdr.ipv4.totalLen, hdr.ipv4.identification, hdr.ipv4.flags,
              hdr.ipv4.fragOffset, hdr.ipv4.ttl, hdr.ipv4.protocol,
              hdr.ipv4.src, hdr.ipv4.dst },
            hdr.ipv4.hdrChecksum,
            HashAlgorithm.csum16);
    }
}
```

这里将 `hdrChecksum` 留在元组之外，等价于把该字段按零计算。`update_checksum` 会写回新值，条件为 `false` 时保留原值。

V1Model 的 `verify_checksum` 通过 `checksum_error` 报告校验失败。使用 TCP/UDP 校验和时，修改受其覆盖的传输层数据或伪首部字段也需要更新相应校验和。

### D.2.5 新增 VLAN 没有正确出现在报文中

检查报头是否有效、各字段是否初始化，以及 Deparser 是否按正确位置调用了 `emit`。还需更新外层以太网的 EtherType，并在 VLAN 头中填写原来的内层类型。

`setValid()` 设置有效位，字段需要另行赋值。Deparser 会跳过无效报头，删除 VLAN 标签时应同时恢复外层 EtherType。完整示例见[第 9 章](../docs/09-Deparser反解析器.md)。

### D.2.6 报文没有从预期端口发出

先读回表项，核对 Ingress 命中的动作和入队时选定的端口。再检查 Egress 是否标记丢弃，并在接收端抓包确认。BMv2 在入队时已确定出端口，处理顺序见[第 11.3.4 节](../docs/11-V1Model架构.md#1134-egress)。

BMv2 可以把报文从入端口发回，[Hello P4](../examples/01-hello/README.md) 就是这样做的。仓库 L2 示例由 Egress 主动过滤回源副本。检查反射时，在同一接口分别捕获进出方向的帧。

若程序使用 `recirculate`，还需追踪报文重新进入 Parser 后的处理。

### D.2.7 修改配置文件后没有生效

编辑本地 `.p4`、JSON 或 CLI 命令文件，不会自动改变运行中的交换机。

| 修改内容 | 应采取的操作 |
| --- | --- |
| 已有表的表项 | 通过对应控制接口写入，并读回确认。通常无需重启交换机 |
| `.p4` 源码 | 重新编译。按编号示例的默认方式重启并加载新 JSON，或通过 P4Runtime 安装匹配的 JSON 和 P4Info |
| `commands.txt` 等文件 | 将命令实际提交给正确实例的 CLI，并检查每条命令的结果 |

仓库编号示例的 `run.sh` 每次都会重新编译源码并启动新实例。02~05 的 `runtime/s1-commands.txt` 按新实例编写，加载前需过滤注释和空行。重复加载可能因表项或多播对象已存在而失败，修改运行中的表项时应使用相应的修改或删除命令，并读回确认。

通过 Thrift 切换 JSON 时，启动 `simple_switch` 时传入 `-- --enable-swap`，再在 CLI 中用 `load_new_config_file` 和 `swap_configs`。使用 P4Runtime 的 BMv2 实验中，`VERIFY_AND_COMMIT` 重装会清空普通表项并恢复默认动作，见[流水线配置动作](../docs/15-P4Runtime控制平面.md#1522-forwardingpipelineconfig)。

## D.3 P4Runtime

### D.3.1 写操作提示不是主控

先查看 `StreamChannel` 的仲裁响应。P4Runtime v1.4.1 对非主控的 `Write` 返回 `PERMISSION_DENIED`。

获得主控资格后，用本连接参加仲裁时的设备 ID、角色和选举 ID 发出 `Write`。保持流和接收循环，继续处理主控资格的变更。历史最高选举 ID 对接管的影响见[第 15 章主备说明](../docs/15-P4Runtime控制平面.md#158-多控制器与主备)。

同一设备、同一角色的选举 ID 由控制系统协调分配。

### D.3.2 匹配类型或表项格式被拒绝

用当前 P4Info 的 `table_id`、`field_id` 和匹配种类逐一检查请求：

| 匹配种类 | 常见错误 |
| --- | --- |
| `exact` | 错用了 `lpm` 等消息分支，或遗漏必需字段 |
| `lpm` | 前缀长度越界、前缀之外仍有非零位。全通配应省略该字段 |
| `ternary` | 掩码为 0 的位置仍设置了值。全通配应省略该字段 |
| `range` | 上下界颠倒。全通配按 P4Runtime 规则省略整个字段 |
| `optional` | 用错消息分支，或把精确匹配 0 当作全通配 |

还要检查优先级和默认表项规则。含 `ternary`、`range` 或 `optional` 键的普通表项需要正整数优先级，P4Runtime 中数值较大者优先。默认表项使用空匹配列表、优先级 0，并通过 `MODIFY` 更新。

批量 `Write` 返回 `UNKNOWN` 时，从 RPC 尾部元数据的 `grpc-status-details-bin` 读取 `INVALID_ARGUMENT` 等逐项错误。解码方式见[第 15.9 节](../docs/15-P4Runtime控制平面.md#159-错误处理与常见陷阱)。

### D.3.3 收不到 `PacketIn`

针对本教程的 `simple_switch_grpc`，按以下路径检查：

1. gRPC 连接、仲裁与持续接收循环是否正常。流水线是否已成功安装。
2. 启动参数 `--cpu-port` 是否与 P4 程序一致，并避开丢弃端口。
3. 数据平面是否真的将目标报文或副本送到 CPU 路径。普通转发不会自动上送。
4. 若程序使用 `@controller_header("packet_in")`，对应头是否已设置有效、初始化字段并按正确顺序输出，且 P4Info 元数据布局与程序一致。
5. 客户端是否识别 `StreamMessageResponse.packet`，并根据 `metadata_id` 解码，而不是假定固定的数组下标。

完整配置见[第 15 章 Packet I/O](../docs/15-P4Runtime控制平面.md#156-packetinpacketout-与计数器实验)。可在 [Packet I/O 与控制器仲裁实验](https://github.com/zhh2001/p4runtime-cn-labs/tree/main/labs/07-stream-arbitration)里观察收发报文和主备切换。

### D.3.4 `bit<9>` 是否必须编码成两字节

对普通的 `bit<W>` 字段，P4Runtime 使用大端字节串，canonical 表示是能容纳该值的最短非空字节串：

| 数值 | `bit<9>` 的 canonical 表示 |
| --- | --- |
| 0 | `b"\x00"` |
| 1 | `b"\x01"` |
| 256 | `b"\x01\x00"` |
| 511 | `b"\x01\xff"` |

接收方应接受数值等价的前导零扩展，例如 `b"\x00\x01"` 表示 1。空串无效，`b"\x02\x00"` 表示 512，超出 9 位范围。BMv2/PI 对空串的处理见 [15.2.3 节](../docs/15-P4Runtime控制平面.md#1523-tableentry-与字节编码)。对端口字段，还要检查接口绑定及丢弃、CPU 端口约定。

字段位宽及 ID 从 P4Info 读取。使用 P4Runtime 类型翻译时，按翻译后的控制平面类型编码。

## D.4 调试方法

### D.4.1 打开 BMv2 日志

下面用原路反射示例记录 `trace` 日志。先按[第 14 章](../docs/14-BMv2编译与运行.md#1441-手工创建-namespace-与-veth)创建手工拓扑，再编译程序。

```bash
mkdir -p build/appendix-d
p4c-bm2-ss --std p4-16 -o build/appendix-d/hello.json \
    examples/01-hello/hello.p4
```

编译成功后，若 Thrift 端口 9090 空闲，可启动交换机。

```bash
sudo simple_switch --device-id 24 --thrift-port 9090 \
    --log-console --log-level trace \
    -i 1@p14s1 -i 2@p14s2 build/appendix-d/hello.json
```

交换机在前台运行，完成后按 Ctrl+C 停止。

需要写文件时，将 `--log-console` 换成 `--log-file build/appendix-d/switch.log --log-flush`，保留所需的日志等级。本机生成的文件名为 `switch.log.txt`，`--log-flush` 使日志及时写入文件。

### D.4.2 在正确的位置抓包

在[第 14 章手工拓扑](../docs/14-BMv2编译与运行.md#1441-手工创建-namespace-与-veth)中配置端口 1 到端口 2 的 L2 转发后，从两个终端分别抓包。

```bash
mkdir -p build/appendix-d
sudo tcpdump -ni p14s1 -Q in -s 0 -w build/appendix-d/in.pcap
```

```bash
sudo tcpdump -ni p14s2 -Q out -s 0 -w build/appendix-d/out.pcap
```

捕获目标报文后，按 Ctrl+C 停止抓包，再读 PCAP。`-Q` 的方向以所在的 Linux 接口为准。反射实验在同一接口观察进出方向，主机侧抓包则进入对应命名空间并使用该主机的接口名。平台未提供 `-Q` 时，可用接口、源地址和负载区分方向。

用 MAC、IP、协议字段和可辨认的负载关联同一帧，再比较修改字段与校验和。若接收接口已有报文而应用没有响应，继续检查主机协议栈及应用的接收情况。

### D.4.3 用 Scapy 构造可识别的报文

按 [14.4.2 节](../docs/14-BMv2编译与运行.md#1442-用-p4net-管理同一拓扑)启动 L2 实验，保留 `--pcap-dir build/ch14/pcap`。从仓库根目录运行 `mkdir -p build/appendix-d`，将以下脚本保存为 `build/appendix-d/send_probe.py`。

```python
from scapy.all import Ether, IP, UDP, Raw, sendp

packet = (
    Ether(src="02:00:00:00:00:01", dst="02:00:00:00:00:02")
    / IP(src="10.14.0.1", dst="10.14.0.2", ttl=64)
    / UDP(sport=1234, dport=9000)
    / Raw(b"appendix-d-probe")
)
sendp(packet, iface="h1-eth0", count=5, inter=0.1, verbose=False)
```

在 `p4net>` 提示符下运行发包命令，然后输入 `exit`，让 BMv2 关闭抓包文件。

```text
h1 cmd build/p4-tools/bin/python build/appendix-d/send_probe.py
exit
```

该解释器须已安装 Scapy。`sendp` 按指定接口和目的 MAC 进行二层发送。从仓库根目录比较端口 1 的入口与端口 2 的出口。

```bash
build/p4-tools/bin/python - <<'PYTHON'
from scapy.all import UDP, rdpcap

def probes(path):
    return [
        packet.original for packet in rdpcap(path)
        if UDP in packet and bytes(packet[UDP].payload) == b"appendix-d-probe"
    ]

ingress = probes("build/ch14/pcap/s1-eth1_in.pcap")
egress = probes("build/ch14/pcap/s1-eth2_out.pcap")
assert len(ingress) == 5, f"入口应收到 5 帧，实际为 {len(ingress)}"
assert ingress == egress, "入口与出口报文字节不一致"
print("PASS：5 帧报文在入口与出口逐字节一致")
PYTHON
```

修改从 PCAP 读出的报文后，删除受影响层的 `chksum` 字段，让 Scapy 在序列化时重新计算。负载长度改变时，也要更新或清除 `IP.len`、`UDP.len` 等长度字段。[Scapy 的 IP、TCP、UDP 序列化实现](https://github.com/secdev/scapy/blob/v2.5.0/scapy/layers/inet.py)

### D.4.4 定位“有入口包，没有出口包”

沿同一帧报文逐段检查：

| 位置 | 应核对的事实 |
| --- | --- |
| 入口 | 接口、端口号、报文字节与长度是否正确 |
| Parser | 提取是否完成，`parser_error` 和有效位是否符合预期 |
| Ingress | 匹配键、命中结果、执行动作及输出元数据 |
| 复制与排队 | 是否选中了出端口、多播组或克隆会话，相关配置是否已经下发 |
| Egress | 是否再次标记丢弃，输出报头是否被修改 |
| 校验和与 Deparser | 更新条件、字段范围、有效位与输出顺序 |
| 出口及主机 | 实际绑定接口是否发出，接收端是否接受 |

重提交或重循环时，继续追踪报文再次进入 Parser 后的处理。并发发包时可用不同负载标记测试帧，再结合日志中的报文标识定位。

### D.4.5 查看 p4c 的中间结果

用 `--dump` 指定目录，以 `--top4` 选择要输出的编译阶段。

```bash
mkdir -p build/appendix-d/dump
p4c-bm2-ss --std p4-16 \
    --dump build/appendix-d/dump --top4 FrontEndLast \
    --toJSON build/appendix-d/hello.ir.json \
    -o build/appendix-d/hello.json examples/01-hello/hello.p4
```

`--top4 FrontEndLast` 输出该阶段的 P4 表示，`--toJSON` 将编译器 IR 写到 `hello.ir.json`。BMv2 加载 `-o` 生成的目标配置 `hello.json`。

只检查头文件展开时，也可使用：

```bash
p4c-bm2-ss --std p4-16 -E examples/01-hello/hello.p4 \
    > build/appendix-d/hello.preprocessed.p4
```

本机执行这条命令时输出完整，标准错误为空，退出码仍为 `1`。用它查看头文件展开内容，确认程序能否用于目标时运行完整编译。相关退出状态见[附录 A.9](A-核心库core.p4解析.md#a9-核对本机使用的源文件)。

## D.5 容易混淆的代码语义

### D.5.1 写字段不会自动使报头有效

给无效报头的字段赋值后，其有效位仍为 `false`，Deparser 会跳过该报头。构造新报头时，先调用 `setValid()`，再初始化所有将输出的字段。

成功的 `extract` 会设置有效位，整份报头赋值会复制源报头的有效性。读取无效报头字段所得的值未规定，见[有效位与字段初始化](../docs/05-类型系统.md#583-有效位与字段初始化)。

### D.5.2 报头相等比较包含有效性

同一报头类型的两个值可以使用 `==`、`!=` 比较：

- 两者均无效时相等，不比较字段内容。
- 仅一者有效时不相等。
- 两者均有效时，所有对应字段都相等才算相等。

### D.5.3 `hash` 的 `max` 是输出范围大小

对 V1Model 的 `hash`，当 `max > 0` 且输出位宽足够时，结果位于 `[base, base + max - 1]`。`max = 0` 时返回 `base`。

若 `base = 0`、`max = 10`，结果为 0~9，用作数组索引时只访问前 10 个槽。需要覆盖更多槽位时，核对哈希范围、数组容量和控制平面配置。范围决定可选槽位，实际分布还取决于哈希算法与输入数据，见[第 11.5.3 节](../docs/11-V1Model架构.md#1153-hash)。

### D.5.4 匹配字段顺序取决于控制接口

| 接口 | 字段如何对应 |
| --- | --- |
| `simple_switch_CLI` | 按加载的 JSON 中的键顺序解释位置参数，可先用 `table_info` 查看 |
| P4Runtime | 通过 `field_id` 识别匹配字段，通过 `param_id` 识别动作参数。消息列表不要求照抄源码声明顺序 |

CLI 中交换两个同位宽的匹配值，可能被正常接受，却写成另一条规则。P4Runtime 按 ID 对应字段，排查时检查 ID 与值是否配对，以及字段是否重复或遗漏。

## D.6 如何整理可复现的问题

保留一个最小 P4 程序、一组可重复的输入及实际下发的表项。说明预期与实际结果，涉及报文路径时附上端口映射、日志和 PCAP。报告渠道及材料清单见[附录 C](C-学习资源.md#c8-如何提问与报告问题)。
