# Bootes CLI 诊断

- status: active
- created: 2026-12-16 16:10 +08:00
- updated: 2026-12-17 03:14 +08:00
- scene: Bootes CLI 诊断

G08：冻结 CLI 1f889341 在 Windows ACP 936 管道下消费含 Unicode 字符的原生 JSON，输入验证正确失败却因 UnicodeEncodeError 而丢失原诊断。CLI 仅为自身文本输出选用 backslashreplace，保留既有编码，不改模型、输入解析、主题或输出制品。13 项主题测试通过，其中正常 CLI 覆盖 UTF-8 原字符和 CP936 转义。用原 spec、相同配置库构建新冻结候选 3728be7b32ed894a742bfc6eeec78ff9fc4982013986da8f708c4ad1ccbefbca；同一配置在新版保留 ValidationError、字段及文件名，无 Traceback、ANSI 或输出文件；在旧版复现编码异常。两冻结制品纳入正式源码门正反对照。未替换生成器安装或发布，未验收 Bootes。

G03/G06：捆绑装配在 configlib 读取前传入来源标签映射，内嵌段使用原包与段名，外部文件仍是实际路径；不替换已格式化的错误文本或修改 include 搜索路径。Windows 正式门的短路径别名差异由规范化入口处理。包测试 111、生成器测试 97；旧冻结制品复现临时目录，新候选在冲突及重复键两类正常入口中退出 1、拒绝输出与 debug-input，保留原始来源标签。窗口候选由 configlib 2a7918f 归档轮包构建，SHA256 1f889341eee20e3ff2edcdc9e362f331f089e13c882048467940d42874de24d6。未发布包、Linux 文件或验收 Bootes 实际工程。

G03：生成阶段的 Pydantic 字段错误不再压成属性 RuntimeError，含 debug-models 路径，复用入口校验的来源显示。终端表格按文本显示 port[output] 及寄存器切片，不解析其中的样式标记。95 项单测通过。冻结 Windows 候选 SHA256 a9313219d8da872e36914bc53ba2aa3dc970e440d4c9265a16b7bce811abbb81，来源对照拒绝上一冻结版。未发布资产或验收实际 Bootes。

G03：消费同次配置装配的来源映射并按字段显示。正常入口公共 PLL 错误显示各自 JSON，捆绑内源显示捆绑文件和段名、外部源指向实际文件，不泄漏临时解包目录。合法分层 C/H 与稳定版相同。以配置库当前源码构建 Windows 冻结候选 SHA256 06478117c11cae9b43440b88b9e96193a6855facc18b06e2a5d9eaded357e87f；候选依赖未发布，不签 Linux 或 Bootes。

G07 实际分层入口复现模板相对 RALF 路径未解析：CLI 直接调用构造函数，模型已有的输入目录入口不可达。仅在有明确输入且模型实现对应方法时传递原入口父目录，无输入或普通模型仍走原构造入口。93 项源码测试通过，覆盖直接、目录、捆绑和无输入形态。以 configlib 0af7f78 源码构建冻结候选 SHA256 9d7897d790e4bbed00d84218e768e9ab07d44aa743a3da08e5276a85868f3aaf，分析表中的路径已核对。公共模板直接、分层与捆绑在同名 RALF 干扰下 C/H 一致；独立故障对照和正式推送门待执行。不签真实 Bootes 或发行包。

候选源码门三阶段及各语义反例通过。使用冻结版从普通与捆绑入口生成公共 PLL，C/H 逐字节一致；跨文件异值与同一 JSON 重复键均在输出前拒绝。离线 pip 预演从 5754fdc 的本地 wheel 装配 0.1.12，无环境安装副作用。源码测试 92 项通过。仅隔离源码检查点具备候选证据，不签 Linux Release 或真实 Bootes。

从已推送 5754fdc 构建 wheel 并隔离安装，Windows 冻结候选 268e967f 的 PyInstaller 分析确认使用该安装路径。补外部依赖菱形引用回归，只发现共享 YAML 一次。接入正式源码门和三项反例：旧捆绑缺外部 JSON、按错误基准解析父引用、漏掉访问去重。提交范围仅依赖候选锁、捆绑实现及测试和对应工作记录；PyPI 0.1.12 尚未发布，不触发主线 Release。

捆绑导入候选：从 configlib 76b0408 构建 sdist 与 wheel，隔离安装后确认 PyInstaller 分析引用该路径。91 项使用安装包的测试通过。以公共 PLL 输入实际执行候选 EXE，普通和捆绑入口均得到相同 C/H，两种冲突顺序均不输出。用同一依赖重建未修改的 CLI，普通基线成功，捆绑入口以缺少 doc/one.json 失败，排除依赖版本差异。候选未上传，0.1.12 尚未发布。

实际 CLI 校验失败时，主题模式 none 缺少 Rich 命名样式，掩盖原错。修复主题模块后源码 88 项测试通过。环境原有依赖 0.1.7 与项目锁定 0.1.10 不符，从本机 wheel 恢复，无须改锁文件。Release 工作流新增独立冻结测试步骤，在 Git Bash 消费本机 Windows 候选通过，旧程序退出时暴露 MissingStyle 并被拒绝。Linux 发布未验证。

旧三件套按正式入口迁移并保留内容，check_five_piece --require-skills-manifest 通过。fetch 后 main 与 origin/main 左右计数 0/0。清除候选源码路径覆盖后，仅使用锁定 configlib 0.1.10 构建 Windows 主题修复候选，实际 workflow 脚本退出 0 并捕获 FileNotFoundError。候选 SHA256 07338c1815b80191d50b83e6caf9adef09013a92742d69ff8851e8ba61f66180。尚无正式提交或远端发布。

提交证据：严格限定三处功能路径（主题模块、回归测试、发布流水线）与仓库五件套迁移。忽略 Windows 候选、内部完整性合同和工具环境。正式 run_code_integrity_gate 三阶段均通过：生产 CLI 和冻结错误诊断、主题所有权、复用唯一命名样式注册；旧 exe、移除命名主题和重复构造主题三个反例都以语义退出 5 拒绝。完整源码 88 项已包含在行为阶段。无配置库候选或其他仓库文件混入。

真实托管提交命令被 publication-evidence-unbound 拒绝；当前仓库没有 .codex/quality-gate.json 或绑定其验收的验证器。没有提交，保留精确暂存集。下一步是让项目正式 source_submission 调用已有实际验收并绑定当前树和制品，区分局部源码检查点与远端发布，不更换命令包装绕过钩子。

增加本地正式源码策略，限定 codex/bootes-cli-diagnostics。验证器要求暂存内容与工作文件一致，使用正式结构和完整性入口，并检查当前树及主题源码/冻结候选的绑定。候选模式不产回执；没有正式发布与资产验证时始终拒绝最终交付签发。

真实宿主已发现并运行 source_submission。首轮正式验收失败，无提交。增加子阶段输出后确认托管 TEMP 路径较长，原始 FileNotFoundError 已显示，但 Rich 折断 absent.json 使 grep 失效。发布烟测固定 COLUMNS=240，保留名称、退出码、无产物及无转义的全部断言；不改产品运行逻辑。

固定发布步骤宽度后，通过该阶段并进入全套源码测试。托管环境的长路径使单测卡片把 clock.json 截断；同一单测固定测试子进程的 UTF-8 和 240 列，继续验证实际 CLI 完整文件名和原始校验信息。
