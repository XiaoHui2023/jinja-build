# Bootes CLI 诊断

## 状态

- status: active
- updated: 2026-12-16

## 期望结果

- G08：`--theme none` 正常显示原输入错误并返回 1。
- G10：正常发布门验证冻结 CLI 后才能交付，不替代 Bootes 系统回归。

## 当前证据

- failure: 旧冻结程序在缺失 include 时抛出 Rich MissingStyle。
- failure: 真实提交被 project-acceptance 的 publication-evidence-unbound 拒绝，尚无项目级绑定验证器及回执。
- success: 当前 Windows 候选通过发布步骤的本机实测，旧程序被同一步拒绝；源测试 88 项通过。

## 已尝试

- 2026-12-16：使用真实 CLI 构造非法配置；修复主题注册层，加入源码及冻结回归。

## 下一步

- 接入项目的正式源码检查点，消费当前范围的完整性合同并通过宿主提交门。发布后回读源码及 Linux 资产。

## 收敛条件

- 版本关联的冻结程序经过正常验收；不扩大为 Bootes 全链验收。
