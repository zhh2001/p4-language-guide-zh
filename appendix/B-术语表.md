# 附录 B · 术语表（中英对照）

本表收录阅读 P4 程序、查阅控制接口和运行实验时常用的概念与名称。词条按英文排序，忽略大小写和标点，代码标识符保留原样。

## A

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| `accept` | 接受解析 | Parser 的内置终态，正常结束本次解析 |
| Action | 动作 | 用 `action` 定义的一组数据平面操作，可由表选择执行，也可在控制块中直接调用 |
| Action data | 动作数据 | 传给动作无方向参数的值，可来自表项、动作成员或默认动作。如 `set_egress(9w2)` 中的 `9w2` |
| Action parameter ID | 动作参数 ID | 在所属动作内标识参数。P4Info 的 `params` 给出 ID，P4Runtime 请求以 `param_id` 引用 |
| Action profile | 动作配置 | 保存动作成员的架构对象。多条表项可通过同一成员 ID 共用动作及其数据 |
| Action profile group | 动作成员组 | 动作选择器中的一组成员 ID，表项通过组 ID 引用。P4Runtime 消息为 `ActionProfileGroup` |
| Action profile member | 动作成员 | 记录一个动作及其动作数据，表项或成员组通过成员 ID 引用。P4Runtime 消息为 `ActionProfileMember` |
| Action selector | 动作选择器 | 支持成员和成员组引用的架构对象。命中引用组的表项后，按 `selector` 字段选择成员并执行其动作。见[间接表示例](../docs/13-注解与高级特性.md#1352-间接表的构造与命名) |
| `advance` | 跳过输入位 | `packet_in` 的方法，从当前游标跳过指定的位数。例如 `advance(32w8)` 跳过 1 字节 |
| Alias | 别名 | P4Info 的 `preamble.alias`。p4c 默认取全名中能在同类对象内唯一定位该对象的最短路径后缀。见[控制平面命名](../docs/13-注解与高级特性.md#1321-name控制平面名称) |
| Annotation | 注解 | 以 `@` 开头的附加说明，如 `@name`、`@atomic`。含义与适用位置由语言、架构或目标规定 |
| `apply` | 应用/执行 | `obj.apply(...)` 调用 Parser、Control 或表实例。Control 的 `apply { ... }` 块定义调用时执行的语句 |
| Arbitration | 主控仲裁 | P4Runtime 服务端按设备和角色判定主控资格，并经双向流通知控制器。见[多控制器与主备](../docs/15-P4Runtime控制平面.md#158-多控制器与主备) |
| Architecture | 架构/体系结构 | 规定可编程块、块间接口、元数据和相关行为。实际执行这些行为的是目标实现 |
| ASIC | 专用集成电路 | 为特定用途设计的集成电路，可作为交换机转发芯片等硬件部件 |
| Atomicity | 原子性 | 一项操作或一组操作对外表现为不可分割的整体，如 P4 的单次 extern 方法调用或 `@atomic` 块。P4Runtime 的 `WriteRequest.atomicity` 决定批内失败如何处理及更新期间报文可见的状态。见[批量操作](../docs/15-P4Runtime控制平面.md#153-rpc-与批量操作) |

## B

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Backend | 后端 | 编译器中面向特定目标生成配置或代码的部分，如 p4c 的 BMv2 后端生成交换机加载的 JSON。见[工具链与编译产物](../docs/14-BMv2编译与运行.md#141-工具链与编译产物) |
| Backup controller | 备份控制器 | 保持 P4Runtime 会话、等待接管主控的控制器，可在角色权限内读取设备上的实体 |
| Bit string | 位串 | 按位表示的值。`bit<W>` 是宽度为 W 的无符号定长位串 |
| BMv2 | 软件交换机框架 | Behavioral Model v2。`simple_switch`、`simple_switch_grpc` 和 `psa_switch` 是其中的目标程序，加载编译器生成的 JSON 执行报文处理 |
| BQE | 缓冲排队引擎 | Buffering Queuing Engine。PSA 中位于 egress 之后的固定功能块，接口与行为见[第 16 章](../docs/16-PSA与TNA简介.md) |

## C

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Canonical bytestring representation | 字节串规范编码 | P4Runtime 对 `bit<W>` 值采用能表示该数值的最短非空大端字节串，如 9 位端口值 `1` 用 `b"\x01"`。见[表项与字节编码](../docs/15-P4Runtime控制平面.md#1523-tableentry-与字节编码) |
| Checksum | 校验和 | 根据规定的数据范围计算的差错检测值。例如 IPv4 报头校验和只覆盖 IPv4 报头 |
| Clone | 克隆/报文复制 | 按架构规定生成报文副本，复制时刻决定副本采用的报文字节，元数据按相应路径的规则传递 |
| Compile time | 编译期 | 编译器检查程序并生成目标产物的阶段。类型位宽、构造实参等值在这一阶段确定 |
| Constructor parameter | 构造参数 | 实例化时绑定的参数，实参在编译期确定。见[运行时参数与构造参数](../docs/10-架构与包.md#109-运行时参数与构造参数) |
| Control block | 控制块 | 用 `control` 定义的数据平面处理块，组织查表、动作及 extern 调用等操作 |
| Control plane | 控制平面 | 计算、维护网络策略并配置数据平面的逻辑，如路由计算和表项更新 |
| Core library | 核心库 | `core.p4`，提供 P4₁₆ 的基础声明。接口说明见[附录 A](A-核心库core.p4解析.md) |
| Counter | 计数器 | 累计报文数、字节数或两者的状态对象。见[第 12.4 节](../docs/12-外部对象Extern.md#124-counter按调用位置计数) |
| `CounterEntry` | 索引型计数单元 | P4Runtime 的读写消息，用 `counter_id` 选定计数器，用 `index` 选定单元。读取时省略 `index` 可查整个数组，写入计数值时用 `MODIFY` |
| CPU port | CPU 端口 | 目标中连接数据平面与控制软件的逻辑报文接口，编号与接入方式由目标约定 |

## D

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Data plane | 数据平面 | 执行报文解析、查表、修改、复制、转发等处理的逻辑，可由硬件或软件实现 |
| Default action | 默认动作 | 表未命中时执行的动作。`default_action` 设定初始配置。无键表每次应用都执行默认动作，`hit` 为 `false` |
| Default entry | 默认表项 | P4Runtime 中表示默认动作配置的 `TableEntry`，以 `is_default_action = true` 标识 |
| Deparser | 反解析器 | 按程序指定的顺序序列化有效报头，通常由架构指定的 `control` 调用 `packet_out.emit` 完成 |
| Digest | 摘要 | 数据平面将程序选定的结构化数据报告给控制平面的机制，可用于 MAC 学习通知等用途 |
| `DigestList` | 摘要列表 | 服务端经 `StreamChannel` 发送的一批摘要记录，同一列表中的记录属于同一个摘要实例 |
| `DigestListAck` | 摘要确认 | 控制器经同一条流返回的确认消息，以 `digest_id` 和 `list_id` 指定收到的摘要列表 |
| Direct counter | 直接计数器 | 绑定到表，每个普通表项各有一个计数单元。V1Model 命中表项时自动计数，Thrift CLI 用表项句柄访问 |
| `DirectCounterEntry` | 直接计数单元 | P4Runtime 的读写消息，用 `table_entry` 指定关联表项。读取时也可请求 `TableEntry` 的 `counter_data` |
| Direct meter | 直接计量器 | 与表绑定，每个普通表项有独立的计量状态。V1Model 用表的 `meters` 属性绑定，BMv2 的 Thrift CLI 用表项句柄配置 |
| `DirectMeterEntry` | 直接计量单元 | P4Runtime 的读写消息，用 `table_entry` 指定关联表项。读取时也可请求 `TableEntry` 的 `meter_config` |
| Drop | 丢弃 | 使报文不再沿相应正常输出路径转发。生效时机和对副本的影响由架构规定 |

## E

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| ECMP | 等价多路径 | Equal-Cost Multipath，在多个等代价下一跳之间分配流量，哈希是常见的选择方法 |
| Egress | 出方向/出向处理 | 面向输出侧的处理阶段。具体可编程块、元数据与处理顺序由架构规定 |
| Election ID | 选举 ID | 控制器在仲裁中提交的 128 位无符号值，先比较 `high`，再比较 `low` |
| `emit` | 输出/写出 | `packet_out` 的方法，按调用顺序将有效报头追加到输出报文 |
| `Entity` | 实体 | P4Runtime 读写使用的消息。每条消息承载一种实体，如 `TableEntry` 或 `CounterEntry` |
| `enum` | 枚举 | 声明一组命名成员。普通枚举列出成员名，可序列化枚举还指定成员编码。见[第 5.7 节](../docs/05-类型系统.md#57-enum-枚举) |
| `error` | 错误类型 | P4 的内置类型。成员用 `error.PacketTooShort` 这样的形式引用，程序可用顶层 `error { ... }` 增加成员。见[核心库标准错误表](A-核心库core.p4解析.md#a2-标准错误) |
| EtherType | 以太网类型字段 | 以太网封装中指示后续协议的 16 位字段，如 `0x0800` 指示 IPv4。见[以太网分类转发](../docs/08-匹配动作表.md#811-完整示例可配置的-ethernet-分类转发) |
| Exact match | 精确匹配 | `exact` 要求键值等于表项指定的值。P4Runtime 下发普通表项时须填写该字段 |
| Explicit cast | 显式类型转换 | 写成 `(目标类型)表达式`。若 `x` 为 `bit<8>`、`y` 为 `bit<16>`，可写 `(bit<16>)x + y` 统一位宽。见[第 4.15 节](../docs/04-语法基础.md#415-显式与隐式类型转换) |
| `extern` | 外部对象/外部函数 | 声明外部对象类型或函数的接口，具体实现由编译器和目标提供 |
| `extract` | 提取 | `packet_in` 的方法，从当前游标读取报头。成功后将报头置为有效，并按实际读取的位数推进游标。变长形式的第二个参数是 `varbit` 字段的位数 |

## F

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Flow | 流 | 按选定字段或条件归类的报文集合，可由五元组或自定义键标识 |
| `ForwardingPipelineConfig` | 流水线配置 | P4Runtime 的配置消息，包含 P4Info、目标配置字节 `p4_device_config` 和可选的 `cookie` |
| FQN (Fully Qualified Name) | 完全限定名 | P4Info 的 `preamble.name` 保存控制平面全名，通常由实例路径和局部名组成。`@name(".routes")` 可将全名设为 `routes`。见[控制平面命名](../docs/13-注解与高级特性.md#1321-name控制平面名称) |
| Frontend | 前端 | 编译器处理源代码语法、名称解析和类型检查的部分。见[编译失败的定位](../docs/14-BMv2编译与运行.md#1422-编译失败的定位) |

## G

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Generics | 泛型 | 通过编译期类型参数描述可复用的类型或接口，如 `<T>`、`<H, M>` |
| `GetForwardingPipelineConfig` | 读取流水线配置 | P4Runtime 查询流水线配置的 RPC，用 `response_type` 选择返回内容，如 `P4INFO_AND_COOKIE` 请求 P4Info 和 cookie |
| gRPC | 远程过程调用框架 | P4Runtime 使用的 RPC 框架，支持普通请求响应和流式调用 |

## H

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Hash | 哈希 | 将数据映射为哈希值，常用于分桶或成员选择。不同输入可能产生相同结果。V1Model 的结果范围由 `base` 和 `max` 参数决定，见[第 12.7 节](../docs/12-外部对象Extern.md#127-hash) |
| Header | 报头 | P4 的 `header` 类型描述字段布局，并具有独立的有效位 |
| Header stack | 报头栈 | 由同一种报头或报头联合体组成的固定容量序列，如 `H[N]`。Parser 可通过 `next` 按顺序提取元素。见[第 5.9 节](../docs/05-类型系统.md#59-报头栈-header-stack) |
| Header union | 报头联合体 | 用 `header_union` 定义的报头集合，其中最多只有一个成员有效 |
| Hit | 命中 | 查表找到匹配的普通表项，表应用结果的 `hit` 为 `true` |
| Hop Limit | 跳数限制 | IPv6 的 8 位跳数限制字段，每个转发节点将其减 1。字段定义见 [RFC 8200 §3](https://www.rfc-editor.org/rfc/rfc8200.html#section-3) |

## I

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| IHL (Internet Header Length) | IPv4 报头长度 | 以 32 位字为单位，合法值为 5\~15，即 20\~60 字节。见 [RFC 791 §3.1](https://www.rfc-editor.org/rfc/rfc791.html#section-3.1) |
| Implicit cast | 隐式类型转换 | 编译器按上下文自动补上的类型转换。若 `x` 为 `bit<8>`，`x + 1` 中的 `int` 常量 `1` 会转为 `bit<8>`。见[第 4.15 节](../docs/04-语法基础.md#415-显式与隐式类型转换) |
| Indexed counter (indirect counter) | 索引型计数器 | 由一组按索引访问的计数单元组成。V1Model 用 `count(index)` 更新指定单元，Thrift CLI 用数组索引访问 |
| Indexed meter (indirect meter) | 索引型计量器 | 由一组按索引访问的计量单元组成。V1Model 用 `execute_meter(index, color)` 更新单元并写出颜色，Thrift CLI 用数组索引配置 |
| Ingress | 入方向/入向处理 | 面向输入侧的处理阶段，其接口和进入路径由架构规定 |
| Instantiation | 实例化 | 在编译期建立 Parser、Control、Package 或可实例化的 extern 的实例，并绑定构造参数 |
| INT | 带内网络遥测 | In-band Network Telemetry，由数据平面采集并报告网络状态。报文携带与报告方式有不同模式 |
| Intrinsic metadata | 架构内置元数据 | 架构赋予特定含义的字段，如端口和时间戳。可读写位置与位宽由接口规定 |
| Invalid header | 无效报头 | 有效位为 `false` 的报头。读取字段所得的值未规定，`emit` 会跳过该报头。见[有效位与字段初始化](../docs/05-类型系统.md#583-有效位与字段初始化) |

## L

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Label | 标签 | 分支或状态的标识。Parser `select` 的分支标签给出匹配值或匹配集合 |
| Learning | 学习 | 根据观测更新转发状态。例如控制器依据源 MAC 和入端口，维护以目的 MAC 为键的转发表 |
| `length()` | 输入报文长度 | `packet_in` 的方法，在支持的目标上返回本次 Parser 输入报文的总字节数 |
| `lookahead` | 预读 | `packet_in` 的方法，从当前游标读取一个定长类型的值，游标保持原位 |
| LPM | 最长前缀匹配 | Longest Prefix Match，用 `lpm` 匹配键值的高位前缀。表中只有一个 `lpm` 字段且其余字段均为 `exact` 时，匹配前缀最长的表项获选 |
| Lvalue | 左值 | 表示可写存储位置的表达式，如变量、可写字段或合法切片 |

## M

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Main package | 顶层包实例 | 完整目标程序中名为 `main` 的包实例，如 `V1Switch(...) main;`。见[第 10.6 节](../docs/10-架构与包.md#106-main顶层包实例) |
| Mask | 掩码 | 三元匹配中，掩码为 `1` 的位按表项值比较，为 `0` 的位通配 |
| `MasterArbitrationUpdate` | 仲裁更新消息 | 控制器提交设备、角色和选举 ID，服务端用同名消息的 `status` 通知仲裁结果 |
| Match-Action | 匹配-动作 | 根据匹配键选择表项，再执行对应动作的处理方式 |
| Match field ID | 匹配字段 ID | 在所属表内标识匹配字段。P4Info 的 `match_fields` 给出 ID，P4Runtime 表项以 `field_id` 引用 |
| Match key | 匹配键 | 每次查表时根据报头、元数据等表达式计算得到的值或值的组合 |
| Match kind | 匹配种类 | 键字段的匹配方式，例如 `exact` 或 `lpm`。基础种类和架构扩展见[附录 A.3](A-核心库core.p4解析.md#a3-匹配种类-match_kind) |
| Metadata | 元数据 | 处理当前报文时使用的辅助信息，包括程序定义与架构提供的字段 |
| Meter | 计量器 | 根据速率和突发容量判定报文颜色，程序据此决定标记、转发或丢弃 |
| `MeterConfig` | 计量配置 | P4Runtime 的计量配置消息。双速率配置用 `cir`、`pir` 指定按秒计的承诺/峰值速率，用 `cburst`、`pburst` 指定按报文数或字节数计的突发容量。Thrift CLI 的速率按微秒计。见[速率与单位](../docs/12-外部对象Extern.md#1252-速率与单位) |
| `MeterEntry` | 索引型计量单元 | P4Runtime 的读写消息，用 `meter_id` 选定计量器，用 `index` 选定单元。读取时省略 `index` 可查整个数组，写入配置时用 `MODIFY` |
| Mirror | 镜像 | 将报文副本送往监测端口或处理器等目的地，常通过克隆和镜像会话实现 |
| Miss | 未命中 | 查表没有找到匹配的普通表项。默认动作仍会执行 |
| Multicast group | 多播组 | 定义复制目的及相关属性，由控制平面配置报文复制机制，例如 PSA 的 PRE |

## N

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Nanomsg | 消息通信库 | BMv2 通过它传递学习通知和事件日志等消息。见[Nanomsg 日志与通知](../docs/14-BMv2编译与运行.md#1434-nanomsg-日志与通知) |
| Network namespace | 网络命名空间 | Linux 用于隔离网络接口、路由表等资源的机制。实验脚本用它为各主机建立独立的网络环境。见[手工创建拓扑](../docs/14-BMv2编译与运行.md#1441-手工创建-namespace-与-veth) |
| New type | 新类型 | `type bit<32> NodeId;` 定义新类型 `NodeId`。它与底层的 `bit<32>` 之间需显式转换。见[第 5.19 节](../docs/05-类型系统.md#519-typedef-与-type) |
| `NoAction` | 空动作 | 核心库定义的空动作，执行后报头、元数据及已设置的转发或丢弃状态保持原样 |

## O

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Object ID | 对象 ID | P4Info 的 `preamble.id`，在一份 P4Info 内唯一。该值为 32 位无符号整数，高 8 位表示对象类型 |
| Optional match | 可选匹配 | 对于 `optional` 字段，表项可匹配指定值，也可通配整个字段 |

## P

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| P4 | P4 报文处理语言 | Programming Protocol-independent Packet Processors，描述网络数据平面行为的领域特定语言 |
| p4c | P4 编译器工具集 | 开源 P4 编译器的前端与多个目标后端，后端决定能生成哪些目标产物 |
| P4Info | P4 控制接口描述 | 编译器生成的 Protobuf 消息，描述控制平面可见的表、动作和资源。客户端用它查找对象 ID、匹配字段和参数类型。见[第 15.2.1 节](../docs/15-P4Runtime控制平面.md#1521-p4info) |
| P4Net | P4 实验框架 | 在 Linux 上搭建 BMv2 实验拓扑、启动交换机并通过 P4Runtime 配置的工具。见[P4Net 交互实验](../docs/14-BMv2编译与运行.md#1442-用-p4net-管理同一拓扑) |
| P4Runtime | P4Runtime 控制接口 | 基于 protobuf 和 gRPC 的标准数据平面控制 API，提供实体读写、流水线配置和异步消息等接口 |
| `p4test` | 语言检查工具 | p4c 工具集中的静态检查入口，用于检查 P4 程序的语法和类型等规则。见[工具链与编译产物](../docs/14-BMv2编译与运行.md#141-工具链与编译产物) |
| Package | 包 | 用 `package` 声明的装配接口，列出实例化时需要的可编程块、子包和其他参数。见[包的类型与约束](../docs/10-架构与包.md#105-package-的类型与约束) |
| Packet | 报文/数据包 | 网络中传输或处理的数据单元，报头与负载的划分取决于协议层次 |
| `packet_in` | 输入报文对象 | 核心库声明的输入 extern，由架构提供给 Parser。各方法的单位和游标变化见[附录 A.4](A-核心库core.p4解析.md#a4-输入对象-packet_in) |
| PacketIn (packet-in) | 上送报文消息 | 服务端经 `StreamChannel` 将报文发给控制器。报文字节在 `payload` 中，`metadata` 可包含入端口等 P4Info 描述的字段 |
| `packet_out` | 输出报文对象 | 核心库的输出 extern，通过 `emit` 向输出报文追加有效报头 |
| PacketOut (packet-out) | 下发报文消息 | 控制器经 `StreamChannel` 将报文发给服务端。报文字节在 `payload` 中，`metadata` 可包含出端口等 P4Info 描述的字段 |
| Packet path | 报文路径 | 报文进入处理阶段的方式。PSA 用输入元数据的 `packet_path` 区分普通转发、克隆、重提交和重循环等路径。见[PSA 输入、输出元数据](../docs/16-PSA与TNA简介.md#1622-输入输出元数据) |
| Parameter direction | 参数方向 | 参数的传递与写回约定。`in` 传入，`out` 在调用结束时写回，`inout` 兼有两步。无方向动作参数可由表项的动作数据提供。见[参数方向修饰符](../docs/04-语法基础.md#48-参数方向修饰符) |
| Parser | 解析器 | 由状态和转移组成的报文解析逻辑，用于提取字段并建立后续处理所需的信息 |
| Parser cursor | 解析游标 | Parser 下一次读取报文时使用的位偏移，以输入报文的第一位为第 0 位 |
| `parser_error` | 解析错误字段 | 架构传给控制块的 `error` 类型字段。V1Model 的 Ingress 和 Egress 都从 `standard_metadata_t` 读取入口 Parser 的错误状态。PSA 的 Ingress 和 Egress 分别从各自的输入元数据读取本侧 Parser 的错误状态。见[第 16.3 节](../docs/16-PSA与TNA简介.md#163-v1model-与-psa-对照) |
| Payload | 负载 | 相对于某层报头而言，位于其后的数据。内层报头也可能属于外层协议的负载 |
| PCAP | 报文捕获格式 | 用于保存报文字节、捕获长度、时间戳等信息的文件格式 |
| PHV | 报文头向量 | Packet Header Vector，某些目标流水线中承载报头字段、元数据等信息的资源 |
| Pipeline | 流水线 | 由架构或实现组织的报文处理路径，报文可能分支、复制或再次进入处理路径 |
| PISA | 协议无关交换架构 | Protocol-Independent Switch Architecture，一类可编程交换机模型，与具体 P4 架构和目标的关系见[第 2 章](../docs/02-P4概述.md) |
| PNA | 可移植网卡架构 | Portable NIC Architecture，定义面向网卡的处理块、元数据和报文路径。见[第 16.5 节](../docs/16-PSA与TNA简介.md#165-pna面向-nic-的架构) |
| PRE | 报文复制引擎 | Packet Replication Engine，按配置和报文元数据执行多播及入口到出口的克隆。见[PSA 流水线](../docs/16-PSA与TNA简介.md#1621-流水线与报文重解析) |
| `Preamble` | 对象公共描述 | P4Info 中记录表、动作等对象共有的 ID、全名和别名的消息。见[第 15.2.1 节](../docs/15-P4Runtime控制平面.md#1521-p4info) |
| Primary controller | 主控控制器 | 仲裁结果为 `OK` 的控制器，可以在对应设备和角色的权限范围内写入转发状态 |
| Priority | 表项优先级 | 多条表项同时匹配时的获选顺序。下发带数值优先级的表项时，BMv2 Thrift 数值小者优先，P4Runtime 数值大者优先。见[接口对照](../docs/08-匹配动作表.md#881-控制平面接口的数值方向) |
| Protocol-independent | 协议无关 | 语言不内置一套固定的网络协议集合。报头布局与处理逻辑由程序描述，仍受目标能力限制 |
| PSA | 可移植交换机架构 | Portable Switch Architecture，规定交换机接口、报文路径和 extern 行为，以提高符合该架构的实现之间的程序可移植性 |
| `psa_switch` | BMv2 的 PSA 目标 | 加载 `p4c-bm2-psa` 生成的 JSON，运行 PSA 的报文处理流程。见[双端口示例](../docs/16-PSA与TNA简介.md#1662-一个完整的双端口示例) |

## R

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Range match | 范围匹配 | 按包含上下界的区间匹配键值，如架构提供的 `range` 匹配种类 |
| `Read` | 读取实体 | P4Runtime 查询实体的 RPC，一次可提交多项查询。客户端遍历响应流并检查最终 RPC 状态 |
| Recirculate | 重循环/再循环 | 将 egress 处理后的报文送回入口 Parser。本教程的 V1Model 实验使用反解析后的字节。见[重提交与重循环](../docs/11-V1Model架构.md#1157-重提交与重循环) |
| Register | 寄存器/状态数组 | 跨报文保存状态的数组。V1Model 用 `read` 和 `write` 按索引访问元素，元素类型由声明指定。见[第 12.6.1 节](../docs/12-外部对象Extern.md#1261-元素类型与读写) |
| `RegisterEntry` | 寄存器单元 | P4Runtime 的读写消息，用 `register_id` 和 `index` 定位单元。`data` 按 P4Info 描述的元素类型编码为 `P4Data`。读取时省略 `index` 可查整个数组，写入用 `MODIFY` |
| `reject` | 拒绝解析 | Parser 的内置终态。`transition reject;` 结束本次解析，保留当前错误值。报文的后续处理由架构决定 |
| Resubmit | 重新提交/重提交 | 在 ingress 后重新进入入口 Parser。本教程的 V1Model 实验使用本轮解析收到的原始报文字节。见[重提交与重循环](../docs/11-V1Model架构.md#1157-重提交与重循环) |
| Role | 角色 | P4Runtime 用角色划分控制操作和实体的访问范围，省略 `role` 时使用默认角色 |
| Runtime | 运行时 | P4 程序在目标上处理报文的阶段，报文字段、元数据和有状态对象的值可变 |

## S

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| SDN | 软件定义网络 | Software-Defined Networking，强调控制与转发职责分离，通过可编程接口管理网络行为 |
| `select` | 选择表达式 | Parser 根据表达式的值选择后继状态，可使用精确值、掩码、范围或值集合等分支标签 |
| Serializable enum | 可序列化枚举 | 以 `bit<W>` 或 `int<W>` 为底层类型，可用作报头字段，也可保存未命名编码。枚举值可隐式转为底层类型，反向需要显式转换。见[第 5.14 节](../docs/05-类型系统.md#514-可序列化枚举与未命名编码) |
| `SetForwardingPipelineConfig` | 设置流水线配置 | P4Runtime 设置流水线配置的 RPC，按 `action` 验证、保存或安装配置。见[配置动作](../docs/15-P4Runtime控制平面.md#1522-forwardingpipelineconfig) |
| `setValid` / `setInvalid` | 设为有效/设为无效 | 分别将报头有效位设为 `true` 或 `false`，报头字段的赋值另行完成 |
| Sign extension | 符号扩展 | 有符号定长整数扩宽时，将原符号位复制到每个新增的高位，保持数值。见[第 4.15 节](../docs/04-语法基础.md#415-显式与隐式类型转换) |
| `simple_switch` | BMv2 的 V1Model 目标 | 加载 BMv2 JSON 运行数据平面，并提供 Thrift 控制接口。见[启动 `simple_switch`](../docs/14-BMv2编译与运行.md#1431-simple_switch) |
| `simple_switch_grpc` | 支持 P4Runtime 的 BMv2 目标 | 运行 V1Model 数据平面，P4Runtime 客户端可通过它配置流水线和表项。见[启动 `simple_switch_grpc`](../docs/14-BMv2编译与运行.md#1432-simple_switch_grpc) |
| SMAC / DMAC | 源 MAC/目的 MAC | Source MAC / Destination MAC，以太网报头中的源地址与目的地址 |
| Stage | 流水级 | 流水线中的处理级，表与硬件流水级的对应关系由编译器的资源映射确定 |
| Standard metadata | 标准元数据 | 架构提供给程序的内置字段，如端口、报文长度和解析错误。V1Model 集中在 `standard_metadata_t`，PSA 按处理阶段拆分结构。见[架构对照](../docs/16-PSA与TNA简介.md#163-v1model-与-psa-对照) |
| State (parser) | 解析状态 | Parser 中的 `state` 节点，包含数据操作和后继状态转移 |
| Static assertion | 编译期断言 | `static_assert` 对编译期已知条件的检查，条件为假时编译失败 |
| `StreamChannel` | 双向流 RPC | P4Runtime 的双向 gRPC 流，承载仲裁更新、报文收发和摘要确认等消息。字段与发送方向见[15.2.4 节](../docs/15-P4Runtime控制平面.md#1524-streamchannel) |
| Sub-parser | 子解析器 | 由另一个 Parser 调用的解析器实例，通常通过 `apply` 执行 |

## T

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Table | 匹配-动作表 | 规定匹配键、允许的动作及其他属性，应用时查找表项并执行选定动作或默认动作 |
| Table entry | 表项 | 普通表项将匹配条件与处理方式绑定。直接表项指定动作及动作数据，间接表项可引用动作成员或成员组。P4Runtime 的 `TableEntry` 也用于读写默认表项。见[表项与字节编码](../docs/15-P4Runtime控制平面.md#1523-tableentry-与字节编码) |
| Target | 目标/目标实现 | 能够执行 P4 程序的硬件或软件报文处理系统，提供具体能力与资源限制 |
| TCAM | 三态内容寻址存储器 | 支持按位匹配 0、1 或不关心的一类硬件存储资源，常用于掩码查找 |
| Ternary | 三元匹配/三态匹配 | `ternary` 用值和掩码描述逐位匹配条件。P4 源码的初始表项可写 `value &&& mask` |
| Thrift | Thrift RPC 框架 | BMv2 的 `simple_switch_CLI` 通过交换机提供的 Thrift 服务配置表项和读取状态。见[Thrift 配置示例](../docs/14-BMv2编译与运行.md#1451-simple_switch_clithrift) |
| TM (Traffic Manager) | 流量管理器 | 承担缓冲、排队、调度等功能的模块，具体组织方式和可配置接口取决于目标与架构 |
| TNA | Tofino 原生架构 | Tofino Native Architecture，面向 Tofino 的元数据、可编程块与 extern 接口。公开工具链及部署条件见[第 16 章](../docs/16-PSA与TNA简介.md) |
| Token bucket | 令牌桶 | 按设定速率补充令牌、按报文或字节消耗令牌的机制，可用于计量或流量整形等功能 |
| Transition | 状态转移 | Parser 中的 `transition` 可以直接指定下一状态，也可用 `select` 根据表达式的值选择下一状态。见[状态转移](../docs/06-Parser解析器.md#64-transition-语句) |
| Truncation | 截断 | 整数缩窄位宽时丢弃高位、保留低位，如 `(bit<9>)16w513` 得到 `1`，见[类型转换](../docs/04-语法基础.md#415-显式与隐式类型转换)。报文被截断后，若剩余数据不足以完成 `extract`、`lookahead` 或 `advance`，Parser 报 `error.PacketTooShort`，见[解析错误](../docs/06-Parser解析器.md#67-verify-与解析错误) |
| TTL (Time to Live) | 生存时间 | IPv4 字段，用于限制报文存活时间，转发时递减。IPv6 对应字段称为 Hop Limit，见 [RFC 791 §3.1](https://www.rfc-editor.org/rfc/rfc791.html#section-3.1) |
| Tuple | 元组 | 有序、可含不同类型元素的组合，如 `tuple<bit<32>, bool>` |
| Type alias | 类型别名 | `typedef bit<32> IPv4Addr;` 为 `bit<32>` 起别名 `IPv4Addr`，两个名字表示同一类型。见[第 5.19 节](../docs/05-类型系统.md#519-typedef-与-type) |

## U

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Underlying type | 底层类型 | 声明可序列化枚举或 `type` 新类型时写在名称前的类型，如 `enum bit<16> EtherType { ... }` 中的 `bit<16>` 和 `type bit<32> NodeId;` 中的 `bit<32>`。转换规则见[枚举](../docs/05-类型系统.md#57-enum-枚举)和[`typedef` 与 `type`](../docs/05-类型系统.md#519-typedef-与-type) |
| `Update` | 单项更新 | P4Runtime 的更新消息，对应 `WriteRequest.updates` 中的一项。`type` 指定 `INSERT`、`MODIFY` 或 `DELETE`，`entity` 指定操作对象 |

## V

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| V1Model | V1Model 架构 | 沿用 P4₁₄ 交换机处理模型的 P4₁₆ 架构，是 BMv2 `simple_switch` 使用的接口 |
| Validity bit | 有效位 | 报头内部记录有效性的布尔状态。`isValid()` 读取该状态，`emit` 只序列化有效报头的字段。协议字段的合法性由程序另行检查。见[有效位与字段初始化](../docs/05-类型系统.md#583-有效位与字段初始化) |
| Value set | 值集合 | 在 Parser 中用 `value_set<T>(size)` 声明，可作为 `select` 分支的匹配条件。控制平面在运行时更新成员。见[第 13.7 节](../docs/13-注解与高级特性.md#137-value_set由控制平面更新-parser-匹配集合) |
| `ValueSetEntry` | 值集合条目 | P4Runtime 的读写消息，用 `value_set_id` 指定集合。`MODIFY` 用 `members` 整体替换成员，空列表清空集合。见[批量操作](../docs/15-P4Runtime控制平面.md#153-rpc-与批量操作) |
| `varbit` | 变长位串 | `varbit<W>` 的 W 表示最大位数，双参数 `extract` 设置字段数据和实际长度，同类型赋值会复制这两者。见[动态宽度](../docs/05-类型系统.md#563-动态宽度-varbitw) |
| `verify` | 解析检查 | 只能在 Parser 中调用。条件为假时记录指定错误并转入 `reject`。见[附录 A.7](A-核心库core.p4解析.md#a7-运行时检查-verify) |
| `veth` | 虚拟以太网接口对 | Linux 中成对出现的虚拟接口，从一端发送的帧由另一端接收。实验中用它连接主机的网络命名空间与 BMv2 端口。见[手工创建拓扑](../docs/14-BMv2编译与运行.md#1441-手工创建-namespace-与-veth) |
| VLAN | 虚拟局域网 | Virtual LAN，用于在二层网络中划分逻辑广播域。常通过 802.1Q 标签标识 |
| VSS | 极简交换机架构 | Very Simple Switch，P4₁₆ 规范用于讲解架构接口与程序装配的示例，见本仓库的 [VSS 示例](../examples/vss/README.md) |
| VXLAN | 虚拟可扩展局域网 | Virtual eXtensible LAN，在 UDP/IP 网络上封装以太网帧，通过 VNI 区分虚拟网络。见 [RFC 7348](https://www.rfc-editor.org/rfc/rfc7348.html) |

## W

| 英文 | 中文 | 说明 |
| --- | --- | --- |
| Wildcard | 通配 | 允许键字段取任意值。含通配的普通表项获选时，`hit` 为 `true`。P4Runtime 通过省略相应的 `FieldMatch` 表示字段全通配 |
| `Write` | 写入实体 | P4Runtime 更新实体的一元 RPC。一个 `WriteRequest` 可包含多项 `Update`，批内失败按 `atomicity` 处理。见[批量操作](../docs/15-P4Runtime控制平面.md#153-rpc-与批量操作) |

## 扩展阅读

- [附录 A · 核心库解析](A-核心库core.p4解析.md)：核对 `packet_in`、`packet_out`、`verify` 和 `NoAction` 等基础接口。
- [第 10 章 · 架构与包](../docs/10-架构与包.md)：区分语言、架构、目标和编译器的职责。
- [第 15 章 · P4Runtime 控制平面](../docs/15-P4Runtime控制平面.md)：核对 P4Info、仲裁、消息方向与实体操作。
- [第 16 章 · PSA 与 TNA 简介](../docs/16-PSA与TNA简介.md)：比较架构接口、可移植性与目标限制。
