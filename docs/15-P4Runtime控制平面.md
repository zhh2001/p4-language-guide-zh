# 15 · P4Runtime 控制平面

本章说明 P4Info、流水线配置、表项更新与 StreamChannel，并用 Python 完成两组实验：配置 L2 单播表，以及通过 PacketIn/PacketOut 中转报文、读取计数器。

需要先运行仓库已有的控制客户端，可直接查看 [15.5.3 节的 ECMP 实验](#1553-运行仓库中的-ecmp-控制客户端)。

## 15.1 P4Runtime 管理什么

P4Runtime 通过 gRPC 配置转发流水线、读写表项和多播组等实体，并通过 PacketIn/PacketOut 在设备与控制器之间传送报文。P4Info 描述流水线向控制器提供的接口。要查询设备上已安装的表项，客户端使用 `Read`。

Extern 的控制方式取决于架构映射和服务端支持。本章用 `CounterEntry` 读取 V1Model 计数器，BMv2 的寄存器接口见 [15.3 节](#153-rpc-与批量操作)。

端口启停和链路配置由设备管理接口负责。本章用 Linux 命名空间和 `ip` 搭建链路，再用 `simple_switch_grpc` 的 `-i` 选项绑定交换机端口。

## 15.2 核心概念

### 15.2.1 P4Info

按 [15.5.1 节](#1551-编译与启动)编译 L2 程序后，打开 `build/ch15/l2_switch.p4info.txtpb`。这是文本 Protobuf 格式的 P4Info。

| 对象     | 本例                                  | P4Info 中的位置                       |
| -------- | ------------------------------------- | ------------------------------------- |
| 表       | `MyIngress.dmac`（别名 `dmac`）       | `tables` 中该表的 `preamble`          |
| 匹配字段 | `hdr.ethernet.dst`，48 位，`EXACT`    | 该表的 `match_fields`，字段 ID 为 `1` |
| 动作     | `MyIngress.forward`（别名 `forward`） | `actions` 中该动作的 `preamble`       |
| 动作参数 | `port`，9 位                          | 该动作的 `params`，参数 ID 为 `1`     |

表和动作的 `preamble` 包含 `name`（全名）、`alias`（别名）和 `id`。在 `dmac` 的 `action_refs` 中，可以找到与 `forward` 的 `preamble.id` 相同的 ID。查找匹配字段 ID 时先选定表，查找动作参数 ID 时先选定动作。

表和动作的 ID 是 32 位无符号整数，高 8 位表示对象类型。给表和动作各加一个 `@id(42)`，得到的 ID 分别为 `0x0200002a` 和 `0x0100002a`。给匹配字段或动作参数加 `@id(7)`，则直接使用 `7` 作为该字段或参数的 ID。

客户端使用与设备当前流水线一致的 P4Info，按全名或别名查找 ID。改名后，自动分配的 ID 可能随之变化。控制平面名称和导出规则见第 13 章的 [`@name`](./13-注解与高级特性.md#1321-name控制平面名称)和 [`@hidden`](./13-注解与高级特性.md#1322-hidden区分控制接口)。

### 15.2.2 ForwardingPipelineConfig

`ForwardingPipelineConfig` 包含 P4Info 和配套的目标配置 `p4_device_config`。BMv2 的目标配置使用编译生成的 JSON 字节。控制器可以附带 cookie 标识这份配置，之后再读回核对。

`SetForwardingPipelineConfig` 的五种动作见 [P4Runtime v1.4.1 第 14 节](https://p4lang.github.io/p4runtime/spec/v1.4.1/P4Runtime-Spec.html#sec-setforwardingpipelineconfig-rpc)。

| 动作                   | 接口行为                                                    |
| ---------------------- | ----------------------------------------------------------- |
| `VERIFY`               | 检查目标能否加载配置，保持当前转发状态                      |
| `VERIFY_AND_SAVE`      | 验证并保存新配置，后续读写使用新配置，报文继续走旧流水线    |
| `VERIFY_AND_COMMIT`    | 验证并安装配置，清除原转发状态                              |
| `COMMIT`               | 切换到待提交的配置，重放保存后收到的写入，请求省略 `config` |
| `RECONCILE_AND_COMMIT` | 保留转发状态并切换配置，由目标决定是否支持                  |

重连时可用 `GetForwardingPipelineConfig` 的 `P4INFO_AND_COOKIE` 查询 P4Info 和 cookie。尚无已知配置时，P4Runtime 的响应省略 `config`。

用 `--no-p4` 启动的 BMv2 在首次安装前返回 `FAILED_PRECONDITION`。`VERIFY_AND_SAVE` 成功后，查询已返回待提交的 P4Info 和 cookie。报文要到 `COMMIT` 后才走新流水线。

`VERIFY` 收到目标无法加载的配置时应返回 `INVALID_ARGUMENT`。BMv2 收到无法解析的 JSON 时实测返回 `OK`。缺少待提交的配置时，P4Runtime 将 `COMMIT` 的返回状态定义为 `NOT_FOUND`，BMv2 实测返回 `UNKNOWN`。携带 `config` 的 `COMMIT` 实测会忽略该字段并提交先前保存的配置，接口定义的返回是 `INVALID_ARGUMENT`。

本章用 `VERIFY_AND_COMMIT` 安装流水线。在 BMv2 上，重装会清空普通表项并恢复 P4 程序定义的默认动作。以本章的 L2 单播示例做切换测试时，两份配置的表和动作接口一致，`RECONCILE_AND_COMMIT` 保留了普通表项。新 P4Info 缺少原有表项所用的表 ID 时，接口定义的返回是 `INVALID_ARGUMENT`，BMv2 实测返回 `UNKNOWN`。此时查询得到新配置，报文仍按旧表项转发。

使用 [第 1.3.1 节](./01-环境搭建.md#131-ubuntu-2404-安装-p4-工具链)的 Ubuntu 软件包（BMv2 1.15.8 / PI 0.1.6）测试带索引型计数器的 L2 单播示例，P4Info 一致时，`RECONCILE_AND_COMMIT` 仍返回 `UNKNOWN`。此时查询返回新配置，计数读回为 0，报文仍走旧流水线。换用 BMv2 1.15.9 / PI 0.1.7 复测，切换保留了表项和计数值。[PI #692](https://github.com/p4lang/PI/pull/692)

实测在 `VERIFY_AND_COMMIT` 和成功的 `RECONCILE_AND_COMMIT` 之后，原多播组仍能复制报文，Thrift CLI 的 `mc_dump` 也能查到该组。此时通过 P4Runtime 读取该组会返回 `NOT_FOUND`。

### 15.2.3 TableEntry 与字节编码

普通表项由 `table_id`、`match` 和 `priority` 定位。向直接表插入表项时，`INSERT` 还要提供动作的 `action_id` 和各参数的 `param_id` 与值。用 `MODIFY` 更新动作时保留原来的匹配条件和优先级。用 `DELETE` 删除时只填定位字段。要调整优先级，先按原优先级删除，再以新优先级插入。

普通表项的 `MODIFY` 可以省略 `action` 来保留原动作。对无直接资源的表，BMv2/PI 实测执行这项操作时返回 `INVALID_ARGUMENT`。

写表项时，`match` 按 P4Info 中的 `field_id` 和匹配种类填写。某个字段全通配时，省略该字段对应的整个 `FieldMatch`。同一张表的 `exact` 字段仍需填写。

| 匹配种类   | `FieldMatch` 的填法                                |
| ---------- | -------------------------------------------------- |
| `exact`    | 提供匹配值                                         |
| `lpm`      | 提供值和前缀长度，按字段位宽计算，前缀以外的位清零 |
| `ternary`  | 提供值和掩码，值在掩码为 0 的位置也清零            |
| `range`    | 提供闭区间的上下界，下界小于等于上界               |
| `optional` | 使用 `optional` 分支指定一个精确值                 |

表含 `ternary`、`range` 或 `optional` 键时，即使省略了全通配字段，普通表项也使用正整数 `priority`。数值较大者优先，可能同时命中的表项用不同的优先级。仅含 `exact`/`lpm` 键时，优先级填 0，由最长前缀决定 LPM 的结果。两种接口的优先级方向见 [8.8.1 节](./08-匹配动作表.md#881-控制平面接口的数值方向)。

读写默认表项时，设 `is_default_action = true`，匹配列表留空，优先级填 0。可修改的默认动作通过 `MODIFY` 更新，省略 `action` 则恢复 P4 程序定义的默认动作。`const default_action` 由程序固定。

对 `bit<W>` 的匹配值和动作参数，先检查数值是否在 P4Info 声明的位宽内，再按大端序编码。Canonical 编码使用能表示该值的最短非空字节串。9 位端口值 1 用 `b"\x01"`，0 用 `b"\x00"`。接收方应接受数值等价的前导零扩展，并拒绝空串和超位宽值。

BMv2/PI 实测把精确匹配值和动作参数中的空串当作 0。两处送入超位宽值时，逐项错误都是 `INVALID_ARGUMENT`。本章脚本使用 canonical 编码。逐项错误的读取方法见 [15.9 节](#159-错误处理与常见陷阱)。

用 `bit<9>` 键测试 LPM 时，BMv2/PI 的前缀计算受字节填充影响。合法的 `0x140/3` 实测返回 `INVALID_ARGUMENT`。写入 `0/3` 后，实测还命中了高 3 位为 `001` 的 `0x040`。使用 `bit<16>` 键的对照实验按最长前缀转发。

对 `bit<9>` 的 `range` 键，实测 BMv2/PI 接受显式的全范围 `0~511`。按全通配规则省略该字段写入时，读回结果也会列出这个范围。

### 15.2.4 StreamChannel

`StreamChannel` 是双向 gRPC 流。请求和响应各自通过 `oneof` 指明本条消息的类型。

| 字段                        | 发送方 | 内容                                                       |
| --------------------------- | ------ | ---------------------------------------------------------- |
| `arbitration`               | 双向   | 客户端提交选举 ID，服务端通知仲裁结果                      |
| `packet`                    | 双向   | 客户端发送 PacketOut，服务端发送 PacketIn                  |
| `digest`                    | 服务端 | 发送结构化摘要列表 `DigestList`                            |
| `digest_ack`                | 客户端 | 发送 `DigestListAck`，以 `digest_id` 和 `list_id` 确认列表 |
| `idle_timeout_notification` | 服务端 | 通知表项已达到空闲超时时间                                 |
| `error`                     | 服务端 | 异步报告流式请求错误，是否上报由服务端决定                 |
| `other`                     | 双向   | 由架构扩展定义的流式消息                                   |

控制器建立流后先发送 `arbitration`，收到 `status.code = OK` 后再执行主控操作，并持续接收后续仲裁通知。Python 请求迭代器耗尽时，gRPC 关闭请求方向。BMv2 随后结束响应流，RPC 状态为 `OK`，该流随即失去主控身份。此时再用该流的选举 ID 提交 `Write`，实测返回 `PERMISSION_DENIED`。[15.5.2 节](#1552-完整控制脚本)用发送队列保持请求流，用接收线程持续处理响应。

Digest 携带 P4 程序选出的结构化记录，确认后相同记录可以再次上报。PacketIn 携带报文及控制器元数据，Clone 生成的副本也可经 CPU 路径送到控制器。见 [15.7 节的 Digest 学习流程](#157-典型模式l2-学习)和 [15.6 节的报文收发实验](#156-packetinpacketout-与计数器实验)。

对支持空闲通知的表，可以用 `idle_timeout_ns` 设置表项的超时时间。通知携带表项的定位字段，收到通知后仍可读到该表项。P4Runtime 要求发送通知后重新计时。

对超时设为 2 秒的同一表项，BMv2 1.15.0 在持续空闲时再次上报。1.15.8 实测在 4.5 秒内无重复通知，表项重新命中并再次超时后又收到通知。[BMv2 老化通知改动](https://github.com/p4lang/behavioral-model/pull/1443)

BMv2/PI 默认关闭流式错误上报。通过 [PI 的 `ServerConfig`](https://github.com/p4lang/PI/blob/5689c91a8a7423781267b27d8b166c49a53904ff/proto/p4/server/v1/config.proto)开启后，发送带有未知元数据 ID 的 PacketOut 会收到 `StreamError`，其中 `canonical_code` 为 `INVALID_ARGUMENT`，`details` 对应 `packet_out`。`DETAILED` 模式还会附带原请求。收到该错误后，实测同一条流仍能收发报文。

## 15.3 RPC 与批量操作

| RPC                           | 作用与返回方式                                        |
| ----------------------------- | ----------------------------------------------------- |
| `Write`                       | 更新表项、计数器值、多播组等实体，一元 RPC            |
| `Read`                        | 按请求读取实体，服务端流式返回，须遍历所有响应        |
| `SetForwardingPipelineConfig` | 按指定动作验证、保存或安装配置                        |
| `GetForwardingPipelineConfig` | 按请求的响应类型获取 P4Info、设备配置及 cookie 等内容 |
| `StreamChannel`               | 双向流式消息                                          |
| `Capabilities`                | 查询服务端声明的 P4Runtime API 版本                   |

BMv2 的 `Capabilities` 实测返回 API `1.3.0`。

`WriteRequest.atomicity` 决定批内失败如何处理，以及报文在更新期间能看到哪些状态。

| 模式                | 批次行为                                                       |
| ------------------- | -------------------------------------------------------------- |
| `CONTINUE_ON_ERROR` | 默认模式。每项都尝试执行，成功项生效。报文可能看到中间状态     |
| `ROLLBACK_ON_ERROR` | 可选。失败时恢复批次开始前的状态，报文可能看到回滚前的中间状态 |
| `DATAPLANE_ATOMIC`  | 可选。报文只看到批次开始前或成功提交后的状态                   |

BMv2/PI 对两种可选模式都在执行更新前返回 `UNIMPLEMENTED`。实测即使批内每项都有效，表项和计数器也保持原值。默认模式下，通过[逐项错误](#159-错误处理与常见陷阱)确认哪些更新失败，再读回设备状态。

服务端可以重新排列同一批次内的更新。有依赖的操作分成多次 `Write`，收到前一次的成功响应后再发送下一次。例如，先创建组成员，再写入引用这些成员的表项。

`ReadRequest.entities` 可放入多个查询。一条 `ReadResponse` 可以合并多个查询的结果，一个查询的结果也可以分布在多条响应中。重叠查询可能返回重复实体。客户端应遍历整个响应流并检查最终的 RPC 状态。

P4Runtime 服务端应尝试处理 `Read` 批次中的各项查询。任一查询失败时，响应流以 `UNKNOWN` 结束，并附上逐项状态。

使用 [第 1.3.1 节](./01-环境搭建.md#131-ubuntu-2404-安装-p4-工具链)的 Ubuntu 软件包（BMv2 1.15.8 / PI 0.1.6）时，读 `RegisterEntry` 返回 `UNIMPLEMENTED`，写入返回 `UNKNOWN`，逐项状态为 `UNIMPLEMENTED`。这套环境可通过 Thrift CLI 读写寄存器。[寄存器读写命令](./12-外部对象Extern.md#1261-元素类型与读写)

BMv2 1.15.9 / PI 0.1.7 支持 `RegisterEntry`。用 P4Info 的寄存器 ID 和 `index` 选择单元，`data` 按 P4Info 的 `type_spec` 编码。省略 `index` 可读整个数组，或用 `MODIFY` 给所有单元写入同一个值。实测同一个 `Read` 请求可读回表项、寄存器和计数器。[PI #692](https://github.com/p4lang/PI/pull/692)

`ValueSetEntry` 的 `MODIFY` 整体替换集合成员，P4Info 的 `size` 给出容量上限。上述两套环境读取它都返回 `UNIMPLEMENTED`，修改时 RPC 外层为 `UNKNOWN`，逐项状态为 `UNIMPLEMENTED`。本教程用 Thrift CLI 配置值集合。[值集合配置](./13-注解与高级特性.md#1372-thrift-cli-配置与验证)

在上述两套环境中，依次查询表项、值集合和计数器时，服务端先返回表项，随后在值集合查询处以 `UNIMPLEMENTED` 结束响应流。`google.rpc.Status.details` 中没有逐项结果。

## 15.4 Python 客户端环境

先按 [1.3.3 节](./01-环境搭建.md#133-python-解释器与依赖)准备 `build/p4-tools`，重新生成 P4Runtime 绑定并运行检查。后续脚本从仓库根目录运行。

导入通过后，按 [15.5.1 节](#1551-编译与启动)启动交换机，再运行 [15.5.2 节的控制脚本](#1552-完整控制脚本)。脚本先等待 gRPC 通道就绪，收到主控仲裁的 `OK` 后才安装流水线。交互式 P4Runtime Shell 的独立安装见 [14.5.3 节](./14-BMv2编译与运行.md#1453-p4runtime-shell)。

## 15.5 动手：配置 L2 单播表

### 15.5.1 编译与启动

从仓库根目录编译第 14 章使用的 [L2 程序](../examples/02-l2-switch/l2_switch.p4)。

```bash
mkdir -p build/ch15
p4c-bm2-ss --std p4-16 --arch v1model \
    -o build/ch15/l2_switch.json \
    --p4runtime-files build/ch15/l2_switch.p4info.txtpb \
    examples/02-l2-switch/l2_switch.p4
```

后续控制脚本从 `build/ch15` 读取这次编译生成的 BMv2 JSON 和文本 P4Info。

新建拓扑时，按 [14.4.1 节](./14-BMv2编译与运行.md#1441-手工创建-namespace-与-veth)的建链命令创建主机、接口和静态邻居项。复用上一章的拓扑时，先停止占用接口的旧交换机，保留主机地址和邻居项。控制脚本按下表的 MAC 和 BMv2 端口写入单播表项。

| 主机    | 主机 `eth0` 的 MAC  | 交换机侧接口 | BMv2 端口 |
| ------- | ------------------- | ------------ | --------- |
| `p14h1` | `02:00:00:00:00:01` | `p14s1`      | 1         |
| `p14h2` | `02:00:00:00:00:02` | `p14s2`      | 2         |

启动前用 `ss -ltn '( sport = :50051 or sport = :9090 )'` 检查 gRPC 的 TCP 50051 和 Thrift 的 TCP 9090 是否空闲。

```bash
sudo simple_switch_grpc --device-id 15 --thrift-port 9090 \
    --log-console --log-level debug \
    -i 1@p14s1 -i 2@p14s2 --no-p4 \
    -- --grpc-server-addr 127.0.0.1:50051 --cpu-port 510
```

启动日志会显示两个接口与端口的绑定，以及 `Server listening on 127.0.0.1:50051`。`--no-p4` 让交换机等待控制脚本安装流水线。脚本中的 `DEVICE_ID = 15` 和 `ADDRESS = "127.0.0.1:50051"` 对应启动参数。本次实验由一个控制器使用默认 role 配置设备。

`--cpu-port 510` 将逻辑端口 510 用作 CPU 端口，供 [15.6 节](#156-packetinpacketout-与计数器实验)的收发实验使用。保留交换机所在的终端，在另一终端从仓库根目录运行 [15.5.2 节的控制脚本](#1552-完整控制脚本)。

### 15.5.2 完整控制脚本

将下面内容保存为 `build/ch15/control.py`。脚本获得主控身份后安装流水线，从 P4Info 查找 ID，再写入两条单播表项。读回时遍历整个响应流，按 ID 和数值核对表项。

```python
from contextlib import contextmanager
from pathlib import Path
import queue
import threading

import grpc
from google.protobuf import text_format
from google.rpc import code_pb2, status_pb2
from p4.config.v1 import p4info_pb2
from p4.v1 import p4runtime_pb2 as pb
from p4.v1 import p4runtime_pb2_grpc as rpc

ADDRESS = "127.0.0.1:50051"
DEVICE_ID = 15


def named(items, name):
    item = next((item for item in items if item.preamble.name == name), None)
    if item is None:
        raise ValueError(f"P4Info 中找不到对象 {name}")
    return item


def field(items, name):
    item = next((item for item in items if item.name == name), None)
    if item is None:
        raise ValueError(f"P4Info 中找不到字段或参数 {name}")
    return item


def uint_bytes(value, bitwidth):
    if not 0 <= value < (1 << bitwidth):
        raise ValueError("数值超出 P4Info 声明的位宽")
    return value.to_bytes(max(1, (value.bit_length() + 7) // 8), "big")


def receive(incoming, timeout=5):
    try:
        message = incoming.get(timeout=timeout)
    except queue.Empty:
        raise TimeoutError("等待 StreamChannel 消息超时") from None
    if isinstance(message, Exception):
        raise message
    if message is None:
        raise ConnectionError("StreamChannel 已结束")
    return message


@contextmanager
def session(election=(0, 1)):
    channel = grpc.insecure_channel(ADDRESS)
    outgoing, incoming = queue.Queue(), queue.Queue()
    stream = worker = None
    try:
        grpc.channel_ready_future(channel).result(timeout=5)
        stub = rpc.P4RuntimeStub(channel)
        stream = stub.StreamChannel(iter(outgoing.get, None))

        def read_stream():
            try:
                for message in stream:
                    incoming.put(message)
            except grpc.RpcError as error:
                incoming.put(error)
            finally:
                incoming.put(None)

        worker = threading.Thread(target=read_stream, daemon=True)
        worker.start()
        request = pb.StreamMessageRequest()
        request.arbitration.device_id = DEVICE_ID
        request.arbitration.election_id.high = election[0]
        request.arbitration.election_id.low = election[1]
        outgoing.put(request)
        yield stub, outgoing, incoming
    finally:
        outgoing.put(None)
        if stream is not None:
            stream.cancel()
        channel.close()
        if worker is not None:
            worker.join(timeout=2)


def require_primary(message, election=(0, 1)):
    if not message.HasField("arbitration"):
        raise RuntimeError("尚未收到仲裁响应")
    update = message.arbitration
    if not update.HasField("status"):
        raise RuntimeError("仲裁响应缺少状态")
    if update.status.code != code_pb2.OK:
        code = code_pb2.Code.Name(update.status.code)
        raise RuntimeError(f"未获得本设备的主控身份（{code}） {update.status.message}")
    if (update.device_id != DEVICE_ID or not update.HasField("election_id")
            or (update.election_id.high, update.election_id.low) != election):
        raise RuntimeError(f"仲裁响应的设备 ID 或选举 ID 与请求不一致\n{update}")


def install(stub, prefix, election=(0, 1)):
    info = p4info_pb2.P4Info()
    text_format.Parse(Path(str(prefix) + ".p4info.txtpb").read_text(), info)
    request = pb.SetForwardingPipelineConfigRequest(device_id=DEVICE_ID)
    request.election_id.high, request.election_id.low = election
    request.action = request.VERIFY_AND_COMMIT
    request.config.p4info.CopyFrom(info)
    request.config.p4_device_config = Path(str(prefix) + ".json").read_bytes()
    stub.SetForwardingPipelineConfig(request, timeout=5)
    return info


def write(stub, updates, election=(0, 1)):
    request = pb.WriteRequest(device_id=DEVICE_ID)
    request.election_id.high, request.election_id.low = election
    request.updates.extend(updates)
    try:
        stub.Write(request, timeout=5)
    except grpc.RpcError as error:
        metadata = dict(error.trailing_metadata() or ())
        data = metadata.get("grpc-status-details-bin")
        if error.code() != grpc.StatusCode.UNKNOWN or not data:
            raise

        failures = []
        status = status_pb2.Status.FromString(data)
        for index, detail in enumerate(status.details, start=1):
            item = pb.Error()
            if detail.Unpack(item) and item.canonical_code != code_pb2.OK:
                code = code_pb2.Code.Name(item.canonical_code)
                failures.append(f"第 {index} 项 {code} {item.message}")
        if not failures:
            raise
        raise RuntimeError("Write 返回 UNKNOWN\n" + "\n".join(failures)) from error


def entry_values(entry):
    action = entry.action.action
    if (len(entry.match) != 1 or not entry.match[0].HasField("exact")
            or not entry.action.HasField("action") or len(action.params) != 1):
        raise ValueError("单播表项应包含一个精确匹配字段和一个直接动作参数")
    match, = entry.match
    param, = action.params
    return (
        entry.table_id, entry.is_default_action, entry.priority,
        match.field_id, int.from_bytes(match.exact.value, "big"),
        action.action_id, param.param_id, int.from_bytes(param.value, "big"),
    )


def main():
    with session() as (stub, outgoing, incoming):
        require_primary(receive(incoming))
        version = stub.Capabilities(pb.CapabilitiesRequest(), timeout=5)
        print("服务端 API 版本：", version.p4runtime_api_version)
        info = install(stub, "build/ch15/l2_switch")
        table = named(info.tables, "MyIngress.dmac")
        action = named(info.actions, "MyIngress.forward")
        key = field(table.match_fields, "hdr.ethernet.dst")
        port_param = field(action.params, "port")
        updates = []
        for port in (1, 2):
            update = pb.Update(type=pb.Update.INSERT)
            entry = update.entity.table_entry
            entry.table_id = table.preamble.id
            match = entry.match.add(field_id=key.id)
            match.exact.value = uint_bytes(0x020000000000 + port, key.bitwidth)
            entry.action.action.action_id = action.preamble.id
            param = entry.action.action.params.add(param_id=port_param.id)
            param.value = uint_bytes(port, port_param.bitwidth)
            updates.append(update)
        write(stub, updates)
        request = pb.ReadRequest(device_id=DEVICE_ID)
        request.entities.add().table_entry.table_id = table.preamble.id
        entries = []
        for response in stub.Read(request, timeout=5):
            entries.extend(entity.table_entry for entity in response.entities)
        expected = sorted(entry_values(update.entity.table_entry) for update in updates)
        actual = sorted(entry_values(entry) for entry in entries)
        if actual != expected:
            raise RuntimeError("读回的单播表项与写入内容不一致")
        for entry in entries:
            print(entry)
        print("PASS：两条单播表项已写入并读回")


if __name__ == "__main__":
    try:
        main()
    except grpc.FutureTimeoutError:
        raise SystemExit(f"等待 gRPC 通道超时（{ADDRESS}）") from None
    except grpc.RpcError as error:
        raise SystemExit(f"P4Runtime {error.code().name} {error.details()}") from None
    except (OSError, RuntimeError, ValueError, text_format.ParseError) as error:
        raise SystemExit(str(error)) from None
    except KeyboardInterrupt:
        raise SystemExit(130) from None
```

从仓库根目录运行。

```bash
build/p4-tools/bin/python build/ch15/control.py
```

读回核对通过后，脚本打印两条单播表项并关闭控制连接，交换机继续使用这些表项。按 [14.4.1 节](./14-BMv2编译与运行.md#1441-手工创建-namespace-与-veth)的命令从两台主机双向 ping，检查转发结果。

脚本每次运行都会重新安装流水线，适用于本节的专用实验实例。批量写入失败时，按请求顺序显示失败项的编号和状态，已成功的更新仍会生效。长期运行的客户端应持续处理仲裁状态变化，失去主控后停止写入，见 [15.8 节](#158-多控制器与主备)。

### 15.5.3 运行仓库中的 ECMP 控制客户端

仓库的 [ECMP 示例](../examples/05-ecmp/README.md#p4runtime-配置方式)提供了完整运行入口。从仓库根目录执行：

```bash
sudo env P4_ECMP_PYTHON="$PWD/build/p4-tools/bin/python" \
    bash examples/05-ecmp/run.sh --p4runtime
```

`P4_ECMP_PYTHON` 只控制 [runtime/ctrl.py](../examples/05-ecmp/runtime/ctrl.py) 使用哪个解释器，报文验证仍由 `sudo` 环境中的 `python3` 执行，需要 Linux Python 3.12+。该模式使用 `simple_switch_grpc`，不依赖 `simple_switch_CLI` 或 P4Runtime Shell。其余命令依赖见[示例总览](../examples/README.md#运行前)。

运行脚本重新编译 ECMP，创建一个发送端与两个下一跳接收端，启动自己的交换机实例，再把设备 ID、地址和本次编译产物传给客户端。客户端确认主控身份并安装流水线，先用一个请求向 `ecmp_group_to_nh` 写入两条下一跳表项。收到成功响应后，再向 `ipv4_lpm` 写入引用该组的路由。写入失败时，客户端会显示失败阶段和服务端返回的逐项错误。三条表项读回并核对通过后，运行脚本接着执行与 Thrift 模式相同的逐帧验证。

实验默认使用 Thrift 9090 和 gRPC 50051，运行前应结束占用这些端口的前一实验，或按示例 README 更换端口。

ECMP 根据下一跳接收端收到的帧检查选路结果。默认完成后清理本次资源，加 `--keep` 可继续观察。单独调用 `ctrl.py` 时，需先准备好网络和交换机，报文验证由运行脚本另行执行。

## 15.6 PacketIn/PacketOut 与计数器实验

### 15.6.1 CPU 端口和报文路径

沿用 [15.5.1 节](#1551-编译与启动)的启动命令，其中 `--cpu-port 510` 与下节 P4 程序的 `CPU_PORT` 一致。510 是 BMv2 的逻辑 CPU 端口，两条主机链路仍由 `-i` 绑定到数据端口 1、2。V1Model 的端口字段为 9 位，CPU 端口取 `1~511` 中的值，须避开数据端口和丢弃端口。本例使用默认丢弃端口 511。

以主机 1 发往主机 2 为例。

1. **PacketIn**。报文从端口 1 进入交换机。P4 程序把 `egress_spec` 设为 `CPU_PORT`，BMv2 在 CPU 端口将报文交给 P4Runtime 服务端。控制器通过 `StreamChannel` 收到报文，从元数据读到 `ingress_port = 1`。
2. **PacketOut**。控制器通过同一条流发回报文和 `egress_port = 2`。BMv2 以入端口 510 注入流水线，Parser 选择 CPU 分支，P4 程序再将报文从数据端口 2 发往主机 2。

省略 `--cpu-port` 时，Packet I/O 关闭。更换 CPU 端口时，同时修改启动参数和 `CPU_PORT`，重新编译程序并启动交换机。CPU 端口与 `-i` 绑定的端口重号时，BMv2 报端口冲突。CPU 端口与丢弃端口重号时，发往该端口的报文在 Ingress 末尾被丢弃。

### 15.6.2 完整 P4 程序

保存为 `build/ch15/cpu.p4`。V1Model 的数据平面端口字段为 9 位。BMv2 要求定长报头的总位宽是 8 的倍数，因此本例的 `cpu_in_t` 和 `cpu_out_t` 各用一个 16 位字段表示端口号。

```p4
#include <core.p4>
#include <v1model.p4>

const bit<9> CPU_PORT = 510;

@controller_header("packet_in")
header cpu_in_t { bit<16> ingress_port; }
@controller_header("packet_out")
header cpu_out_t { bit<16> egress_port; }
struct headers { cpu_in_t cpu_in; cpu_out_t cpu_out; }
struct metadata { }

parser MyParser(packet_in packet, out headers hdr,
                inout metadata meta, inout standard_metadata_t sm) {
    state start {
        transition select(sm.ingress_port) {
            CPU_PORT: from_cpu;
            default: accept;
        }
    }
    state from_cpu {
        packet.extract(hdr.cpu_out);
        transition accept;
    }
}
control MyVerifyChecksum(inout headers hdr, inout metadata meta) {
    apply { }
}
control MyIngress(inout headers hdr, inout metadata meta,
                  inout standard_metadata_t sm) {
    counter(512, CounterType.packets) received;
    apply {
        if (sm.parser_error != error.NoError) {
            mark_to_drop(sm);
            exit;
        }
        received.count((bit<32>)sm.ingress_port);
        if (hdr.cpu_out.isValid()) {
            bit<16> port = hdr.cpu_out.egress_port;
            if (port == 1 || port == 2) {
                sm.egress_spec = (bit<9>)port;
            } else {
                mark_to_drop(sm);
            }
            exit;
        }
        sm.egress_spec = CPU_PORT;
    }
}
control MyEgress(inout headers hdr, inout metadata meta,
                 inout standard_metadata_t sm) {
    apply {
        if (sm.egress_port == CPU_PORT) {
            hdr.cpu_in.setValid();
            hdr.cpu_in.ingress_port = (bit<16>)sm.ingress_port;
        }
    }
}
control MyComputeChecksum(inout headers hdr, inout metadata meta) {
    apply { }
}
control MyDeparser(packet_out packet, in headers hdr) {
    apply { packet.emit(hdr.cpu_in); }
}
V1Switch(MyParser(), MyVerifyChecksum(), MyIngress(), MyEgress(),
         MyComputeChecksum(), MyDeparser()) main;
```

普通端口的报文从 `start` 直接转到 `accept`，整帧留在未解析的负载中。CPU 端口送入的报文先提取 `cpu_out`，成功后该报头变为有效。Ingress 在计数前检查 `parser_error`，再用 `cpu_out` 的有效位识别下发报文。CPU 报头不足 2 字节时，提取失败，报文在计数前丢弃。

先用 `p4test` 检查程序，再生成 BMv2 JSON 和 P4Info。

```bash
p4test --std p4-16 build/ch15/cpu.p4
p4c-bm2-ss --std p4-16 --arch v1model \
    -o build/ch15/cpu.json \
    --p4runtime-files build/ch15/cpu.p4info.txtpb \
    build/ch15/cpu.p4
```

### 15.6.3 PacketOut 的解析与去头

`@controller_header` 描述控制器报文元数据，不会自动完成 P4 程序里的解析和封装。本机服务端把 PacketOut 元数据转换为前置 CPU 报头，再接上 `payload`，从 CPU 端口注入。

Parser 提取 `cpu_out` 时消耗前置的两个字节。Ingress 确认 16 位出端口值是 1 或 2 后才转换成 9 位，避免把 513 等值截断成端口 1。发往数据端口时，`cpu_in` 保持无效，Deparser 跳过该报头，BMv2 把未解析的负载按原字节输出。

发送 PacketOut 时，按 P4Info 的 `packet_out` 定义，为每个字段填写一项元数据，`metadata_id` 填对应的字段 ID。本例的 `egress_port` 用非空的大端序字节串表示，端口 2 的最短编码是 `b"\x02"`，补前导零的 `b"\x00\x02"` 也有效。服务端应丢弃元数据与 P4Info 不匹配的 PacketOut。

下表是 BMv2/PI 开启流式错误上报时的实测结果。CPU 入端口计数取自本例计数器的索引 510。

| PacketOut 元数据                                  | CPU 入端口计数 | 实测结果                                                            |
| ------------------------------------------------- | -------------- | ------------------------------------------------------------------- |
| 省略 `egress_port` 或将它的值留空                 | 加 1           | 以 `egress_port = 0` 注入，由本例 Ingress 丢弃                      |
| 同一 `egress_port` ID 先填 1 再填 2               | 加 1           | 采用最后一项，从端口 2 发出                                         |
| 使用未知字段 ID，或填写超出 16 位的值（如 65536） | 不变           | 注入前拒绝，`StreamError` 的 `canonical_code` 为 `INVALID_ARGUMENT` |

用目标端口抓包确认报文是否发出。开启错误上报的方法见 [15.2.4 节](#1524-streamchannel)。

### 15.6.4 PacketIn 的封装与计数

普通端口收到的报文被送到 CPU 端口 510。Egress 将 `cpu_in` 标为有效并写入原入端口，Deparser 把这个 2 字节报头加在原始帧前。BMv2/PI 按 P4Info 中的 `packet_in` 定义读取这两个字节，将字段 ID 和编码后的入端口值放入 `metadata`，将原始帧完整放入 `payload`。例如，入端口 1 对应的元数据值是 `b"\x01"`。

`MyIngress.received` 按入端口统计通过本例 Parser 错误检查的报文。以主机 1 发往主机 2 的一帧为例，交换机从端口 1 收到帧时，索引 1 加 1，随后控制器收到 PacketIn。控制器发回 PacketOut 后，报文从 CPU 端口再次进入 Ingress，索引 510 加 1，帧再从端口 2 发出。用 `ping` 验证时，请求帧和应答帧分别计数。

### 15.6.5 Python 中转与计数器读取

保存为 `build/ch15/packetio.py`，与 `control.py` 放在同一目录。它复用前面的连接代码，按 `metadata_id` 取值，并通过 P4Info 确定计数器 ID。

```python
from control import (DEVICE_ID, pb, session, receive, require_primary,
                     install, named, field, uint_bytes)


def read_counts(stub, counter_id, index=None):
    query = pb.ReadRequest(device_id=DEVICE_ID)
    entry = query.entities.add().counter_entry
    entry.counter_id = counter_id
    if index is not None:
        entry.index.index = index

    counts = {}
    for response in stub.Read(query, timeout=5):
        for entity in response.entities:
            entry = entity.counter_entry
            counts[entry.index.index] = entry.data.packet_count
    return counts


def main():
    with session() as (stub, outgoing, incoming):
        require_primary(receive(incoming))
        info = install(stub, "build/ch15/cpu")
        cpu_in = named(info.controller_packet_metadata, "packet_in")
        cpu_out = named(info.controller_packet_metadata, "packet_out")
        in_port = field(cpu_in.metadata, "ingress_port")
        out_port = field(cpu_out.metadata, "egress_port")
        counter = named(info.counters, "MyIngress.received")
        print("READY：等待 PacketIn，Ctrl+C 结束", flush=True)
        while True:
            try:
                message = receive(incoming, timeout=1)
            except TimeoutError:
                continue
            if message.HasField("arbitration"):
                require_primary(message)
                continue
            if message.HasField("error"):
                raise RuntimeError(str(message.error))
            if not message.HasField("packet"):
                continue
            values = {item.metadata_id: item.value for item in message.packet.metadata}
            port = int.from_bytes(values[in_port.id], "big")
            if port not in (1, 2):
                continue
            request = pb.StreamMessageRequest()
            request.packet.payload = message.packet.payload
            item = request.packet.metadata.add(metadata_id=out_port.id)
            item.value = uint_bytes(3 - port, out_port.bitwidth)
            outgoing.put(request)
            print("PacketIn 入端口：", port, "负载字节数：", len(message.packet.payload), flush=True)

            counts = read_counts(stub, counter.preamble.id, port)
            print("该入端口计数：", counts[port], flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
```

保持 15.5.1 节的交换机运行，启动：

```bash
build/p4-tools/bin/python build/ch15/packetio.py
```

该脚本安装 `cpu` 流水线，会替换 L2 程序并重置转发状态。看到 `READY` 后，保持客户端运行，在第三个终端执行 [14.4.1 节的双向 ping](./14-BMv2编译与运行.md#1441-手工创建-namespace-与-veth)，观察 PacketIn 的入端口、负载长度、计数器值及另一主机的收包结果。Ctrl+C 关闭客户端，这时数据平面仍把主机报文送往 CPU，因此不会继续完成中转。

`read_counts` 用 `CounterEntry.index.index` 指定要读的单元。传入 `0` 会设置外层的 `index` 消息，只读取索引 0。省略参数会让 `index` 消息保持未设置，读取整个数组。本例有 512 个单元。

要查看实验留下的计数，先用 Ctrl+C 退出 `packetio.py`，保留交换机运行。把下面的代码保存为 `build/ch15/counters.py`。它重新获得主控身份，查询已安装流水线的 P4Info，读取指定索引和整个数组，最后清零索引 1 的包数并读回。

```python
from control import DEVICE_ID, pb, session, receive, require_primary, named, write
from packetio import read_counts


with session() as (stub, _, incoming):
    require_primary(receive(incoming))
    request = pb.GetForwardingPipelineConfigRequest(
        device_id=DEVICE_ID,
        response_type=pb.GetForwardingPipelineConfigRequest.P4INFO_AND_COOKIE,
    )
    info = stub.GetForwardingPipelineConfig(request, timeout=5).config.p4info
    counter_id = named(info.counters, "MyIngress.received").preamble.id

    print("索引 1：", read_counts(stub, counter_id, 1)[1])
    print("索引 0：", read_counts(stub, counter_id, 0)[0])
    print("数组单元数：", len(read_counts(stub, counter_id)))

    update = pb.Update(type=pb.Update.MODIFY)
    entry = update.entity.counter_entry
    entry.counter_id = counter_id
    entry.index.index = 1
    entry.data.packet_count = 0
    write(stub, [update])
    print("清零后的索引 1：", read_counts(stub, counter_id, 1)[1])
```

```bash
build/p4-tools/bin/python build/ch15/counters.py
```

BMv2 可以读回包数和字节数，写入时按 P4Info 声明的单位更新。本例的单位是 `PACKETS`，上面的 `MODIFY` 清零包数。有流量时，各次读数可能对应不同的时刻。

P4Runtime 将省略 `data` 的 `MODIFY` 定义为保留原值，并允许省略 `index` 写入整个数组。BMv2/PI 实测省略 `data` 会清零指定单元的包数，整组写入则返回逐项 `UNIMPLEMENTED`。

实验结束后，停止交换机和已启动的抓包进程，再按 [14.4.1 节](./14-BMv2编译与运行.md#1441-手工创建-namespace-与-veth)删除本次命名空间和接口。

## 15.7 典型模式：L2 学习

学习的目标是根据源 MAC 和入端口更新目的 MAC 转发表，使后续发往该 MAC 的报文能够选择正确的出端口。

1. 主控从当前 P4Info 查找 Digest ID，用 `INSERT` 写入对应的 `DigestEntry` 启用上报。用 `MODIFY` 更改配置，用 `DELETE` 停止上报。
2. P4 程序在需要学习时生成包含源 MAC 和入端口的记录。主控收到 `DigestList` 后，按 P4Info 中的记录类型和字段顺序解码 `data`。[第 12.9 节的 `digest` 示例](./12-外部对象Extern.md#129-digest向控制平面报告数据)
3. 把学到的源 MAC 作为目的 MAC 表项的键，把入端口写入转发动作。未命中的帧可以沿用 `02-l2-switch` 的泛洪路径。
4. 处理完列表后，在同一条 `StreamChannel` 发送 `DigestListAck`，填入该列表的 `digest_id` 和 `list_id`。

每批记录应互异。`max_list_size` 限制批内条数，`max_timeout_ns` 限制首条待发记录的等待时间。达到批量上限或等待时间后，服务端尽力发送一批。`ack_timeout_ns` 控制已上报记录在去重缓存中的保留时间。收到匹配的确认或缓存到期后，数据平面再次生成的相同记录可以进入新批次。

在数据平面抑制已学到的记录时，要识别 MAC 迁移，学习表的匹配条件还需区分入端口。实测仅以源 MAC 命中 `NoAction` 时，该 MAC 换到另一个端口也会命中，控制器收不到这次迁移的记录。

BMv2/PI 实测攒批和去重的等待时间都可能超过配置。将 `max_list_size` 设为 2、`max_timeout_ns` 设为 0.8 秒，单条记录在约 2.4 秒后上报。将 `ack_timeout_ns` 设为 0.7 秒，约 0.9 秒后再次生成的同一记录仍被去重。

`ack_timeout_ns = 0` 关闭已上报记录的去重缓存。此时 BMv2/PI 实测在 `max_list_size = 2` 的配置下送出一批 4 条记录，其中两条相同。

可以用三次 `ping` 比较确认前后的上报结果。[P4Runtime 中文教程的 Digest 事件上报实验](https://github.com/zhh2001/p4runtime-cn-labs/blob/main/labs/08-digest/README.md)

## 15.8 多控制器与主备

服务端按 `(device_id, role)` 分组仲裁。控制系统为同组的活跃连接分配各自的 `election_id`。它是 128 位无符号数，先比较 `high` 再比较 `low`，例如 `(1, 0)` 大于 `(0, 9)`。新连接提交已被同组活跃连接使用的选举 ID 时，服务端以 gRPC 状态 `INVALID_ARGUMENT` 结束新流。

| 仲裁通知中的 `status.code` | 含义                                                     |
| -------------------------- | -------------------------------------------------------- |
| `OK`                       | 本连接是主控                                             |
| `ALREADY_EXISTS`           | 本连接是备份，通知中的 `election_id` 是当前主控的选举 ID |
| `NOT_FOUND`                | 当前没有主控                                             |

控制器持续接收仲裁通知。更高的选举 ID 接管后，原主控收到 `ALREADY_EXISTS`，后续写入返回 `PERMISSION_DENIED`。本章使用默认角色，实测备份可以读取计数器，发 `Write` 或设置流水线时会收到 `PERMISSION_DENIED`。BMv2/PI 将 PacketIn 交给主控，并丢弃备份发来的 PacketOut。

P4Runtime 在同一设备和角色内保留已见过的最高选举 ID。主控断开后，较低 ID 的备份须提交至少达到该历史值的选举 ID，收到 `OK` 后才能接管。BMv2/PI 实测会直接提升仍在线且选举 ID 最高的备份。例如，`(1, 0)` 断开后，`(0, 9)` 收到 `OK`，随后用原选举 ID 即可写入。

按 P4Runtime 接口定义，省略 `election_id` 的连接保持待命。BMv2/PI 实测将其按 `(0, 0)` 参加仲裁，单独连接时会收到 `OK`。

## 15.9 错误处理与常见陷阱

Python 客户端从 `grpc.RpcError.code()` 读取 RPC 状态码，从 `details()` 读取错误文字。`trailing_metadata()` 中的 `grpc-status-details-bin` 可解码为 `google.rpc.Status`，批量操作的逐项状态在该消息的 `details` 字段中。

- 整个请求在执行前被拒绝时，看 RPC 状态。BMv2/PI 在流水线尚未安装时对 `Read` 和 `Write` 返回 `FAILED_PRECONDITION`。拒绝两种可选的 `Write` 原子性模式时，RPC 状态为 `UNIMPLEMENTED`，返回的 `google.rpc.Status.details` 为空。
- `Write` 批内有更新失败时，RPC 状态为 `UNKNOWN`。按请求顺序解包 `details` 中的 `p4.v1.Error`，成功的项也有位置，对应 `canonical_code = OK`。实测按新表项、重复表项、新表项的顺序执行三个 `INSERT`，逐项状态为 `OK`、`ALREADY_EXISTS`、`OK`，两条新表项均生效。[第 15.5.2 节的 `write` 函数](#1552-完整控制脚本)
- `Read` 的异常可能在迭代响应时出现，`try` 要覆盖整个遍历过程。在 [15.3 节的值集合批读用例](#153-rpc-与批量操作)中，客户端先收到表项，继续迭代时遇到 `UNIMPLEMENTED`。计数器可以单独再次读取。

| 现象                                         | 检查重点                                                                                    |
| -------------------------------------------- | ------------------------------------------------------------------------------------------- |
| `p4.v1` 导入失败或含结构体的 P4Info 解析失败 | 核对解释器，并按 [1.3.3 节](./01-环境搭建.md#133-python-解释器与依赖)重新生成绑定、运行检查 |
| 等待 gRPC 通道超时                           | 检查交换机是否启动，gRPC 地址是否和启动参数一致                                             |
| 建连后写请求被拒绝                           | 仲裁响应是否成功、请求流是否仍开放、设备 ID/role/选举 ID 是否一致                           |
| 表项更新返回 `ALREADY_EXISTS` 或 `NOT_FOUND` | 读回表项，确认它是否存在，再决定插入、修改或删除                                            |
| 数值编码错误                                 | 大端序、非空字节串、声明位宽、LPM 前缀外位或 ternary 掩码外位                               |
| PacketIn 收不到                              | CPU 端口配置、P4 路径、CPU 头有效位和 emit 顺序、主控流是否存活                             |
| PacketOut 无输出                             | 元数据 ID 与值、Parser 的 CPU 分支、出端口检查和去头逻辑                                    |
| `UNIMPLEMENTED`                              | 先确定状态来自整个 RPC 还是批内某项，再核对服务端对相应操作的支持                           |

写请求超时后，先读回受影响的表项，再决定是否重试。已生效的表项再次执行 `INSERT` 会返回逐项 `ALREADY_EXISTS`。

## 15.10 P4Runtime 与 Thrift 的边界

`simple_switch_grpc` 可以同时提供 P4Runtime 和 Thrift 接口。P4Runtime 用 P4Info 中的 ID 定位表和计数器，通过 `StreamChannel` 传递 PacketIn、PacketOut 和摘要。`simple_switch_CLI` 通过 Thrift 按对象名称和表项句柄操作。[第 14.5.1 节的 Thrift 命令](./14-BMv2编译与运行.md#1451-simple_switch_clithrift)

用 P4Runtime 向 `MyIngress.dmac` 写入单播表项后，实测同一实例的 Thrift `table_dump` 也能看到该表项。P4Runtime 读取这张表时，从 BMv2 取得匹配键和动作，从 PI 的表项记录取得 `metadata`。

| Thrift 操作 | P4Runtime 读回结果 | 数据面结果 |
| ----------- | ------------------ | ---------- |
| 将已有表项的出端口从 2 改为 3 | 动作参数为 3，`metadata` 取自原先的 P4Runtime 记录 | 从端口 3 发出 |
| 新增一条从端口 2 转发的表项 | 读取该项或整表时，先收到实体，最终以 `INTERNAL` 结束，错误文字为 `Table state out-of-sync with target` | 从端口 2 发出 |
| 删除已有表项 | 按该键读取时返回空结果 | 后续报文走默认动作 |

索引型计数器实测可由两种接口读到相同的包数和字节数。用 Thrift 新建的多播组可用 `mc_dump` 查看，发包也能验证复制结果。P4Runtime 按组 ID 读取该组时返回 `NOT_FOUND`。

实验中，同一张表的写入统一使用一种接口。排查两种接口并用的实例时，结合读流的最终状态、Thrift 读回结果和出端口报文判断实际转发。读流错误的读取方法见 [15.9 节](#159-错误处理与常见陷阱)。

## 15.11 本章小结

控制器通过 `StreamChannel` 确认主控身份，并持续接收仲裁通知。安装流水线时使用配套的 P4Info 和目标配置，读写表项时按当前 P4Info 查找对象 ID 和字段位宽。批量 `Write` 返回逐项状态时，按请求顺序定位失败项。用 `Read` 核对设备状态时，遍历响应并检查最终 RPC 状态，再用报文验证实际转发。

在 BMv2 的 Packet I/O 实验中，CPU 端口、P4Info 中的控制器元数据和 P4 程序中的 CPU 报头处理需要相互对应。可以结合 PacketIn 的负载、目标端口收到的帧和入端口计数核对中转路径。

## 15.12 下一步

P4Runtime 中文教程使用 P4Net 和 BMv2 搭建实验。

- 读回直接计数器和索引型计数器，配置并核对计量器。[实验 05 · Counter 与 Meter](https://github.com/zhh2001/p4runtime-cn-labs/blob/main/labs/05-resources/README.md)
- 用成员和组配置 ECMP，在两个接收端抓包验证多播复制。[实验 06 · Action Selector 与 Multicast](https://github.com/zhh2001/p4runtime-cn-labs/blob/main/labs/06-selector-replication/README.md)
- 观察控制器主备切换，验证接管后的写入权限和 Packet I/O。[实验 07 · Packet I/O 与控制器仲裁](https://github.com/zhh2001/p4runtime-cn-labs/blob/main/labs/07-stream-arbitration/README.md)

下一章比较不同架构的处理接口和报文路径，并用 BMv2 双端口实验验证从 V1Model 迁移到 PSA 时的转发和丢弃行为。[第 16 章 · PSA 与 TNA 简介](./16-PSA与TNA简介.md)
