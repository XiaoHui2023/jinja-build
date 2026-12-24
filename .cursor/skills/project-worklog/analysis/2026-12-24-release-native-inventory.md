# 冻结运行库

- type: analysis
- status: active
- created: 2026-12-24 16:32 +08:00
- updated: 2026-12-24 16:58 +08:00
- scene: 冻结运行库

从上一版已验证 Linux ELF 读取 staticx 归档：外层含 glibc 2.23、NSS 和 zlib，内层还有单独打入的 bzip2、libffi、liblzma 等。不能用内层 Python 安装包的许可证替代外层。正式新包要求从实际构建环境解析系统包版本和来源。

CI 51547220758 的 Windows 通过；Linux 完成冻结和 StaticX，但因 Rich 通知缺失拒绝生成归档。后继候选以显式嵌入包名单收集许可证，按安装的 Ubuntu 包下载源码并核 .dsc 摘要，StaticX 随附构建用源码。核对 Conda 冻结原生包的缓存许可证。源码 91 项和新 Windows 归档 16 项通过；Linux 原生分发门待托管运行。

把本次验证的索引、Windows ZIP 和独立 EXE 摘要交给既有源码门禁；它不能授权替换正式 Release。

CI 51548517146 的 Windows 通过；Linux 构建时发现本地缓存缺 bzip2 许可证。后继候选从已安装包记录读取原包地址和摘要，验包后提取许可，保留严格缺失检查。已用后继源码重打并检查 Windows ZIP；Linux 复验待跑。

CI 51549470249 确认 Conda bzip2 原包也缺许可文件。对实际 1.0.8 新增上游发布标签原文来源，已下载并核对独立索引的 SHA-256；其余缺失仍拒绝。当前源码的 Windows 解包回归通过。
