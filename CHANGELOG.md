# 更新日志

## v1.2.0

- [基础网络自检](docs/01-环境搭建.md#144-验证-p4net-基础网络)和[交互式 L2 实验](docs/14-BMv2编译与运行.md#1442-用-p4net-管理同一拓扑)由 Mininet 迁移到 P4Net。五个编号实验沿用原有 `run.sh` 入口。环境自检和实验脚本支持从含空格的仓库路径运行。
- 修订 16 章正文和附录 A~D，补充解析错误、表项优先级、架构接口及 BMv2 目标行为的验证。新增[语法与编译速查](appendix/E-语法与编译速查.md)和[TCP 选项解析示例](examples/tcp-options/README.md)。
- 扩充[P4Runtime 实验](docs/15-P4Runtime控制平面.md)，涵盖主备接管、批量错误、Packet I/O 和计数器。新增 Python 消息绑定重建脚本，修复含结构体定义的文本 P4Info 解析问题。ECMP 客户端补充批量写入的逐项错误报告，并在读回校验时拒绝空字节串。
- 扩充 [V1Model 与 PSA 双端口对照实验](docs/16-PSA与TNA简介.md#1662-一个完整的双端口示例)，用 PCAP 核对只含以太网头的报文能否转发，以及输入不足 14 字节时是否丢弃。
- [学习资源](appendix/C-学习资源.md)增加 P4 Cases、P4Runtime 中文实战教程和 TT-INT 论文及实现的入口。

验收通过的项目包括环境自检、五个编号实验、ECMP 的 P4Runtime 模式、两项 P4Net 实验和 PSA 双端口对照。VSS 与 TCP 选项示例通过 `p4test` 静态检查。

## 历史版本

- [v1.1.0](https://github.com/zhh2001/p4-language-guide-zh/releases/tag/v1.1.0)
- [v1.0.0](https://github.com/zhh2001/p4-language-guide-zh/releases/tag/v1.0.0)
