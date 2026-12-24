---
name: project-design-notes
description: >-
  jinja-build 当前设计与约束。变更见 project-changelog；预加载见 project-preload-skills。
---

# 设计笔记（当前有效）

> 变更决议见 `.cursor/skills/project-changelog/SKILL.md`。

- 冻结包的动态模型依赖由 PyInstaller 规格声明。组包后必须用解压出的二进制和同包示例验证有效渲染与错误路径；校验失败不产出可发布归档。发布流程同时验 Linux 产物和 Windows 组包，正式资产还须回下载核对。

- `--theme none` 保留 Rich 命名样式定义但禁用终端样式输出。冻结产物发布前必须验证缺失配置引用仍显示原错误，退出 1 且不生成文件。

## 设计意图（像设计图）

**jinja-build** 用 Jinja2 把「模板 + 输入配置 + 模板目录内的 `models.py`」生成一组输出文件。单一入口 **`src/`**：本地渲染，`-t` 模板、`-i`/`-b` 输入、`-o` 输出。

**不做**：HTTP 服务、callback 编排、Verilog filelist、捆绑 rg/fd、为模板仓库自动生成或维护 Markdown 结构说明（由用户在各自仓库自行维护文档）。

`src/__main__.py` 为脚本入口；包内用 `_` 前缀模块（`from _core import Core`）。**非** setuptools 单包 `src layout`（无 `src/jinja_build/` 包名目录）。

## 主入口 · 数据流与模板环境

```text
输入配置 -> models.py 末类实例 -> to_dict(含 property) -> 模板上下文
                |
                +-> 全局：models 中各类名 + 主类公开实例方法（函数调用语法）
                +-> 过滤器：内置常用函数 + 主类公开实例方法（管道语法）
```

- **主数据类**：`models.py` 中**最后一个** `class` 为输入配置实例化的类型；其前的类注册为模板**全局**（类型名 -> 类对象），供模板引用类型本身。
- **渲染环境**：`StrictUndefined`；`jinja2.ext.do`、`loopcontrols`；`SafeDictEnvironment` 对 dict 优先按键访问。
- **渲染上下文**：同一输入模型只在输入构建阶段执行一次 `build_render_context`；并行模板任务共享该 context，不缓存模板输出。模板渲染阶段应视为只读，不在模板或过滤器中修改 context 内对象。
- **dict 方法兼容**：`TemplateView` 保持 key 优先；只有 dict 不含同名 key 时才额外支持模板显式调用 `items()`、`keys()`、`values()`、`get()`。例如 `data.items` 仍读 key，`data.items()` 才是方法调用。
- **Jinja attribute 兼容**：`TemplateView.get_item` 在真实下标/键访问失败后，对字符串 key 回退到属性解析，使 `map(attribute='qty')` 与 `item.qty` 对 Pydantic/dataclass/普通对象保持一致。
- **搜索路径**：模板所在目录 + 模板根（目录模式为 `-t` 指向的目录）。

## 主入口 · 过滤器（硬性）

1. **内置过滤器**：每个模板环境自动注册一组常用函数（`replace`、`upper`、`lower`、`strip`、`len`、`min`、`max`、`sorted`、`sum`、`format`、`split`、`join` 等），语法为 **`{{ 值 | 过滤器名(参数…) }}`**。实现见 `src/_utils/_filters.py` 的 `build_builtin_filters()`；在 `get_env` 中写入 `env.filters`。
2. **models.py 实例方法作过滤器**：主数据类上**非 `_` 开头**的**普通实例方法**（`inspect.isfunction`）同时注册为过滤器，绑定当前输入实例；管道左侧值忽略，参数传给方法。例：`def title(self): …` → `{{ '' | title }}` 或保留 **`{{ title() }}`** 全局调用（向后兼容）。
3. **不再**把整个 `builtins` 注入模板全局；常用能力走过滤器。`len` 等仍可通过过滤器或 Jinja 自带 `length` 使用；`BASE_GLOBALS` 仅保留少量全局（如 `len`）供 `{{ len(items) }}` 旧模板。
4. **类函数范围**：仅主数据类（`class_map[-1]`）上定义的函数；不自动收集继承自第三方基类的无关方法。

## 主入口 · property 与模板变量（硬性）

- `to_dict` 在序列化 **Pydantic `BaseModel`、dataclass、普通实例** 时，除字段/属性外须合并 **`@property` 只读值**（`type(obj)` 上 `property` 描述符），**不覆盖**已有同名字段。
- **property 求值失败**（含构建模板上下文与 `to_dict`）须 **抛出异常并 Rich 报错**，不得静默跳过或落成 `UndefinedError`。
- 模板渲染期 **models 实例方法 / 嵌套 property** 的 Python 异常同样 **Rich 展示**（模板行 + `models.py` 等用户代码行），经 `AlreadyReportedError` 非零退出。
- 模板中 **`{{ label }}`** 直接读 property，与字段同级；**不要**把 property 当成过滤器。

## 主入口 · 原有设计特性（用户向行为摘要）

### 模板目录

- `-t` 仅接受模板目录；`rglob("*.j2")` 扫描，输出保留相对层级。
- 目录内默认 `models.py`（`-mf` 可改）。

### 数据建模

- 配置经 `configlib.load_config` 载入为 dict，再 `主类(**data)` 实例化。
- 模板侧拿到的是整理后的 dict（含嵌套结构与 property），不是原始配置文件。

### 空白输出

- 用户向表述：**渲染结果为空时**不写文件、不创建空目录（实现为 `strip()` 后为空）。

### 批量渲染

- `-b` 与 `-i` 互斥；每项输入输出到 `output/<输入文件 stem>/`。
- stem 重复时 `ValidationError`。

### 并行

- 任务 = 输入 × 模板；`ThreadPoolExecutor`，`max_workers = min(任务数, cpu_count)`。

### 导入子脚本

- `models.py` 经 `importlib` 加载；**整次 `run()`** 把 `models.py` 父目录插入 `sys.path`（结束后移除），加载期与渲染期（含 `@property` 内延迟 `import`）均可解析同目录模块。
- 单独调用 `load_module` 时仍为加载过程内的临时路径，结束后恢复。
- 用户向：**使用绝对路径导入**（如 `from demo_lib.formats import slugify`）；子目录**不必**放 `__init__.py`。
- 不同模板目录的 models 模块名隔离（实现细节，**不写**进 `model.md`）。

### 主入口参数（与 `src/__main__.py` 一致）

| 长参数 | 短参数 | 说明 |
| --- | --- | --- |
| `--template` | `-t` | 模板目录 |
| `--output` | `-o` | 输出路径或批处理根目录 |
| `--input` | `-i` | 单份输入配置；省略则空 dict |
| `--batch` | `-b` | 多份输入，与 `-i` 互斥 |
| `--models-filename` | `-mf` | 默认 `models.py` |
| `--theme` | — | 错误配色：`auto`（仅读 `COLORFGBG`，否则 dark）/ `light` / `dark` / `none`；默认 `auto` |

## 来自用户/团队的硬性要求

1. **依赖**：`Jinja2`、`pydantic`、`python-library-configlib==0.1.7`、`rich`；`packages = []`，`pip install -e .` 只拉依赖。
2. **开发脚本**：Windows 用 `update.bat`、`test.bat`、`example.bat <示范名>`；Linux/macOS/Git Bash 用 `update.sh`、`test.sh`、`example.sh <示范名>`。均在仓库根 `.venv` 下执行；测试为 `python -m unittest discover -s tests`。
3. **文档分工**：根 **`README.md`** / **`config.md`** / **`model.md`** 三专档分工（见下节 **`model.md`**）；`examples/` 各子目录 README；模板仓库说明由用户自行维护。Agent 口径**只**在本 skill；禁止把本 skill 全文抄进源码注释或 README。
4. **中文措辞**：`forbidden-doc-comment-vocabulary`；README 文首不写命令表。

## 打包（PyInstaller + staticx）

- **`tools/pack.sh`**（Linux / macOS / Git Bash）、**`tools/pack.bat`**（Windows）：默认打主入口；`.venv` + `pip install -e .` + PyInstaller；仅 `pack.sh` 在 Linux 上再 staticx（`patchelf`）。
- 根目录 `jinja-build-cli.spec`；`upx=False`；无 `tools/bin` 捆绑。
- 可执行名：`jinja-build` / `jinja-build.exe`。

## GitHub Release（自动发布：滚动 + staticx）

- **模式**：push **`main`** → `.github/workflows/release.yml` 在 Ubuntu 16.04 容器内 PyInstaller + **staticx** → frozen smoke → CI 覆盖 **`v{version}`** tag 与同名 Release 附件。
- **版本**：`pyproject.toml` `[project].version`（当前 `0.0.0`）；滚动模式下**默认不改** version。
- **CI 脚本**：`tools/ci_pack_ubuntu16.sh`（Miniconda py310 + `tools/pack.sh src`）。
- **发布门禁**：`dist/jinja-build` 跑 `examples/filters` 完整流程并 grep 输出。
- **附件**：`jinja-build`、`jinja-build-{version}-linux.tar.gz`（含 README / config.md / model.md / images）。

## 用户向 `model.md` 专档（定稿结构）

与根 **`model.md`** 对齐；修订时保持下列目录，**不**擅自恢复已删段落（适用场景句、项目结构树、模块隔离用户向说明等）。

| 节 | 内容 |
| --- | --- |
| 开篇 | 默认 `models.py`；**两条**列表：末类作数据结构入口；递归 `*.j2` |
| **Pydantic / dataclass / 普通类** | 各 `Item` + `Models` 最小代码示例；**无**节末适用场景说明 |
| **过滤器** | 「支持以下过滤器」+ **四条**列表：models 中的普通函数、models 中的 property 函数、jinja 内置过滤器、python 内置函数 |
| **导入子脚本** | 「使用绝对路径导入」+ 目录树（`demo_lib/formats.py`，无 `__init__.py`）+ import 示例 |
| **可选文件** | 「渲染结果为空时」不写盘 + `{% if %}` 与 yaml 示例；**无**节末用途说明 |

过滤器用户向四分法 vs 实现：`property` 作模板变量（`{{ name }}`）；主类实例方法作全局函数与管道过滤器；`build_builtin_filters()` 注册常用管道函数；Jinja 环境自带过滤器与 `BASE_GLOBALS`（如 `len`）并存。细则见上节「过滤器」「property」。

## 与当前实现的对齐

- **过滤器注册**：`get_env` 先 `build_builtin_filters()`，再合并当次输入的 `build_model_method_filters`。
- **全局方法**：`_build_template_extras` 仍暴露 `title()` 等函数调用，与过滤器双轨。

## 示范仓库 `examples/`（教学）

- 索引：[examples/README.md](../../examples/README.md)；子目录无序号前缀，各含 README、`models.py`、`config.yaml`、`.j2`。
- 发行压缩包含 `examples/`（不含各目录 `generated/`）。
- 生成：`example.bat <目录名>` 或 `example.sh <目录名>`（**无** run-all）；产物在 `examples/<名>/generated/`（gitignore）。
- 内置过滤器不覆盖 Jinja 自带 `sum`/`min`/`max`/`sorted`。

## 备忘与待定

- 根目录总览 README 待定。
- `staticmethod` / `classmethod` 是否纳入过滤器：当前仅普通实例方法。
