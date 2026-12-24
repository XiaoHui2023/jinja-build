# 冻结生成器动态模型验收

- status: active
- created: 2026-12-24 14:11 +08:00
- updated: 2026-12-24 14:11 +08:00
- scene: 冻结发布

已用本机旧 Windows EXE 渲染实际 Clock Tree 模板，模型导入时报缺 graphlib，退出 1。Linux 发布原有烟测没有带 graphlib 的模型；Windows 本地组包没有冻结运行门。修复打包收集并在实际解压包上验证，保护工作树原有三处用户修改。

候选 Windows EXE 用正式 spec 在独立 F 盘构建目录生成；最终 ZIP 解包覆盖 9 个随包示例，以及环路和缺 include 两个失败输入。继续做旧包负例、真实 Clock Tree 及远端交付检查。

旧 EXE 在候选组包入口仍因缺 graphlib 被拒绝，未放行 ZIP；新 EXE 通过实际 Clock Tree 普通 69、纯配置 71、拒绝 16。独立检出重新冻结并验 ZIP；源码 88 个测试通过。待托管 Linux 构建和正式资产回下载验收。

仅绑定已验证的发行输入和 Windows 制品，源码检查点不授权正式发版。
