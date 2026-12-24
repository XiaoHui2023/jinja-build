# 冻结运行库

- type: analysis
- status: active
- created: 2026-12-24 16:32 +08:00
- updated: 2026-12-24 16:32 +08:00
- scene: 冻结运行库

从上一版已验证 Linux ELF 读取 staticx 归档：外层含 glibc 2.23、NSS 和 zlib，内层还有单独打入的 bzip2、libffi、liblzma 等。不能用内层 Python 安装包的许可证替代外层。正式新包要求从实际构建环境解析系统包版本和来源。
