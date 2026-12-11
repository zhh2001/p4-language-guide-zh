# 示例代码

这里的五个编号示例使用 P4<sub>16</sub>、V1Model 和 BMv2，从报文反射逐步扩展到静态转发、ACL 和 ECMP。每个目录都有源码、运行脚本和验证程序，可以单独运行。`vss/` 和 `tcp-options/` 分别是架构与子解析器阅读示例，使用 `p4test` 检查语言规则。

## 选择一个实验

| 目录 | 主要内容 | 配置方式 | 对照章节 |
| --- | --- | --- | --- |
| [01-hello](./01-hello/README.md) | 入端口反射，逐字节检查返回帧 | 无表项配置 | [第 3 章](../docs/03-第一个P4程序.md) |
| [02-l2-switch](./02-l2-switch/README.md) | 静态单播、未知目的地址泛洪、回源副本过滤 | Thrift | [第 8 章](../docs/08-匹配动作表.md)、[第 11 章](../docs/11-V1Model架构.md) |
| [03-ipv4-router](./03-ipv4-router/README.md) | LPM、MAC 改写、TTL 递减与 IPv4 校验和 | Thrift | [第 6 章](../docs/06-Parser解析器.md)、[第 11 章](../docs/11-V1Model架构.md) |
| [04-acl](./04-acl/README.md) | 五元组 ACL、优先级与计数，允许后查二层转发表 | Thrift | [第 8 章](../docs/08-匹配动作表.md)、[第 12 章](../docs/12-外部对象Extern.md) |
| [05-ecmp](./05-ecmp/README.md) | CRC32 选路、同流稳定性与两个出口的报文核对 | Thrift 或 P4Runtime | [第 12 章](../docs/12-外部对象Extern.md)、[第 15 章](../docs/15-P4Runtime控制平面.md) |
| [vss](./vss/README.md) | VSS 架构接口与静态检查 | 本仓库未提供运行目标 | [第 10 章](../docs/10-架构与包.md) |
| [tcp-options](./tcp-options/README.md) | 报头联合体栈与 TCP 选项解析 | 子解析器接口 | [第 5 章](../docs/05-类型系统.md)、[第 6 章](../docs/06-Parser解析器.md) |

## 运行前

先按[第 1 章](../docs/01-环境搭建.md)准备环境。下面的命令均从**仓库根目录**执行，已有工具链可先运行：

```bash
sudo bash examples/check-env.sh
```

[check-env.sh](./check-env.sh)编译 Hello P4，再验证一帧报文能否由 BMv2 原样返回。脚本结束时清理本次创建的资源。这个自检覆盖编译和单帧反射，各示例的完整验证由对应的 `run.sh` 执行。

编号示例由 `run.sh` 直接创建 network namespace 和 veth 链路，运行时需要 root 权限。第 14 章还有一个 [P4Net 交互式 L2 实验](../docs/14-BMv2编译与运行.md#1442-用-p4net-管理同一拓扑)。编号示例的依赖如下。

| 用途 | 依赖 |
| --- | --- |
| 编译编号示例 | `p4c-bm2-ss` 及随工具链安装的 `core.p4`、`v1model.p4` |
| 默认方式运行编号示例 | Linux、Bash、`simple_switch`、`ip`、`python3` |
| 02~05 的运行脚本 | `timeout` |
| 02~05 的 Thrift 配置 | `simple_switch_CLI` |
| 02~04 的连通性检查 | `ping` |
| 手工抓包 | `tcpdump` |
| VSS 与 TCP 选项的语言检查 | `p4test` |

01、02、03、05 的验证程序使用 `os.setns`，需要 Linux Python 3.12+。04 的验证程序使用 BMv2 文件端口，需要 Python 3.10+。编号示例的逐帧验证均使用 Python 标准库。

05 的 `run.sh --p4runtime` 改用 `simple_switch_grpc`，控制客户端另需 gRPC、protobuf 和 P4Runtime 生成的 Python 模块。系统 `python3` 负责报文验证，`P4_ECMP_PYTHON` 可为控制客户端单独指定解释器。配置方法见 [ECMP 的 P4Runtime 配置说明](./05-ecmp/README.md#p4runtime-配置方式)。

## 编译、验证与保留拓扑

以 Hello P4 为例，单独检查编译可执行：

```bash
bash examples/01-hello/build.sh
```

`build.sh` 默认把 BMv2 JSON 与 `.p4info.txtpb` 写入示例目录，也可用第一个参数指定输出目录。相对路径以执行命令时所在的目录为准，路径含空格时用引号括起来。BMv2 加载 JSON 执行转发，P4Info 描述控制平面接口。本仓库的 Thrift 配置使用 JSON 中的对象信息，ECMP 的 P4Runtime 模式则使用 P4Info 和 JSON 安装流水线。

运行完整实验：

```bash
sudo bash examples/01-hello/run.sh
```

`run.sh` 自动将当前源码重新编译到临时目录，按各例的流程启动 BMv2、加载配置并调用 `verify.py` 检查报文。默认验证成功后退出并清理资源，编译、配置或验证失败时返回非零状态。其他编号示例使用同样的入口，具体测试内容见各目录 README。

需要继续抓包或查看表项时，加上 `--keep`：

```bash
sudo bash examples/01-hello/run.sh --keep
```

验证通过后，脚本打印可直接复制的观察和重新验证命令，以及日志位置。结束时按 Ctrl+C，脚本清理自己创建的资源。手工启动的抓包程序应先停止，需要保存的日志也应在退出前复制。

各示例的 `verify.py` 参数和权限要求不同。通常由 `run.sh` 调用，独立运行时请参考相应 README。ACL 的文件端口验证可以使用普通用户运行，其他示例需要访问已创建的网络命名空间。

## 目录结构

```text
<编号示例>/
├── README.md                  # 原理、拓扑、依赖与验证方法
├── <程序名>.p4                # P4 源码
├── build.sh                   # 编译，可指定输出目录
├── run.sh                     # 创建拓扑、配置、验证与清理
├── verify.py                  # 报文验证
└── runtime/                   # 02~05 提供，01 无此目录
    ├── s1-commands.txt        # Thrift 配置命令
    └── ctrl.py                # 仅 05 提供，P4Runtime 客户端
```

`runtime/s1-commands.txt` 按新建的交换机实例编写。`run.sh` 会过滤注释和空行，再检查配置结果。手工加载时也先按对应 README 过滤命令，已有实例中的表项使用相应的修改或删除命令更新。

VSS 的架构声明、参考程序及 `p4test` 检查命令见其 [README](./vss/README.md)。

TCP 选项目录提供可复用的子解析器及其 [README](./tcp-options/README.md)，说明输入边界、支持的选项种类和语言检查命令。

## 如何判断结果

各例的验证重点如下，运行后可对照脚本输出与对应 README 中的检查项目：

- Hello P4 分别从两个端口发包，检查发送主机收到的反射帧，并逐字节比较内容。
- L2 示例检查单播、泛洪和 ping。IPv4 路由示例还会核对 MAC、TTL、校验和及丢弃行为。
- ACL 示例在文件端口实例中精确核对报文和计数器，再用三主机拓扑检查允许、拒绝路径。
- ECMP 示例把两个下一跳作为接收端，逐帧核对哈希选路、同流稳定性和输出报头。
- VSS 查看 `p4test` 的退出状态与诊断，检查类型、参数方向和包实例装配。
- TCP 选项检查子解析器的类型、状态转移和提取表达式，调用方按说明传入选项区长度。

逐帧检查以验证程序设置的观察窗口为准，具体用例和等待时间见各例 README。

## 遇到问题时

先保留失败命令及输出，确认问题发生在哪一步：

| 现象 | 先检查什么 |
| --- | --- |
| 找不到编译器或交换机命令 | 安装路径，以及普通用户与 `sudo` 使用的 `PATH` |
| Python 模块无法导入 | 实际调用的解释器及其依赖，P4Runtime 模式还要检查客户端环境 |
| 控制端口被占用 | 使用相应 README 中的环境变量为本次实例另选空闲端口 |
| CLI 配置报错 | 是否用了本例的新实例，是否重复加载，以及具体命令的错误输出 |
| 报文验证失败 | 对照当前源码、表项与输出端口，查看脚本打印的交换机日志 |

02~05 的 Thrift 端口默认为 9090，各脚本提供独立的端口环境变量。05 的 P4Runtime 模式还使用 gRPC 端口。变量名和使用条件见各示例 README，通用定位方法见[附录 D](../appendix/D-常见问题.md)。

新增示例时写清输入范围、配置方法和验证预期。贡献说明见[项目首页](../README.md#参与修改)。
