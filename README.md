![VECTOR / CAELORA](assets/caelora-banner-light.svg)

# caelora-sdd

**面向编码智能体的轻量规格驱动开发（Spec-Driven Development, SDD）技能包与零依赖本地检查器**

中文 · [English](README.en.md) · Python >= 3.9（仅标准库） · Claude Code / Codex / Cursor · [MIT 许可证](LICENSE)

---

`caelora-sdd` 把项目里的「现行模块规格」与「历史任务流水」分开存放：让编码智能体改代码前先读一页薄规格卡和当前在途短任务，把已完结的旧记录留在归档目录里，减少每轮对话重复消耗的 Token（模型处理文字的额度），同时降低盲扫源码改坏既有规则的风险。

## 为什么需要轻量规格驱动开发（SDD）？

用编码智能体持续迭代一个项目两三周后，通常会遇到三类损耗：

1. **上下文越积越厚**：`AGENTS.md`、`CLAUDE.md` 与单张 `todo.md` 混杂了几个月前已完结的任务记录和作废讨论，每次新开会话都要为陈旧流水重复消耗额度。
2. **缺少模块规格导致反复盲扫**：模块对外输入输出、角色权限与异常返回没有成文记录，智能体修一个小问题也要翻遍源码目录，容易误改原有业务约定。
3. **重型工程框架难以在团队落地**：需要配置后台服务、数据库、云端账号或一串第三方依赖的规格工具，个人维护成本高，协作者拉下代码后也难以直接运行。

**轻量规格驱动开发（Lightweight SDD）**的思路很直接：

- **热区保持精简**：每轮常读的门牌、规格索引、决策账和单张模块卡均设定明确行数上限，只写调用方需要依赖的现行行为。
- **冷区完整归档**：已完结的任务卡与被替代的旧决策原样移入 `history/` 目录，保留工程历史，但平时不进入模型阅读列表。
- **卡片优先，失配回读源码**：有模块卡时先读卡定位；模块尚未建卡，或卡片描述与实际报错不一致时，定向读取对应实现并在修复后更新卡片。
- **提交前本地门禁**：用随仓库提交的 Python 标准库单文件脚本检查暂存一致性、文档断链、大文件与常见凭证格式。

## 核心功能

| 功能模块 | 解决的问题与工作方式 |
| --- | --- |
| **冷热分账上下文** | 限定常读文件篇幅（`docs/spec/index.md` ≤ 60 行、`decisions.md` ≤ 120 行、单张模块卡 ≤ 80 行、`tasks/todo.md` ≤ 60 行），超长或完结未归档时由检查器给出提示。 |
| **一页模块规格卡** | 每张卡片集中在 80 行内写明模块职责、接口输入输出、角色允许/拒绝表、业务正反场景与前端返回示例，避免开局全仓盲扫。 |
| **`AGENTS.md` / `CLAUDE.md` 自适应门牌** | `init` 自动识别项目现有文件：仅有 `CLAUDE.md` 时直接追加带标记短门牌；新项目或已有 `AGENTS.md` 时写入 `AGENTS.md` 并默认生成 `@AGENTS.md` 引用（识别软链与硬链接共享文件，保留原有 LF/CRLF 换行，跳过代码块内的示例标记）。 |
| **随仓零依赖单脚本** | `init` 将 `.caelora/caelora_sdd.py` 复制到目标项目中；随 Git 提交后，未安装全局 Skill 的队友也能在 macOS、Linux、Windows 直接运行 `gate` 与 `audit`。 |
| **提交前 `gate` 体检** | Git 仓库内默认检查暂存区与工作区分叉、Markdown 本地断链与越界链接、重复决策编号、超过 50 MB 的大文件及常见私钥/令牌格式；报错仅输出相对路径、行号与错误码，不回显敏感原文。 |
| **老项目基线止血与无损卸载** | 存量项目可用 `audit --save-baseline` 记录既有断链和超长文件，后续只拦截新增问题；执行 `uninstall` 可精确移除注入的门牌块与未修改的检查脚本，保留项目原有文档。 |

## 修一个 Bug 要读什么？（虚构示例对比）

仓库内置了一个可运行的图书借阅逾期计费**虚构示例**（[`examples/minimal-shelf-app/`](examples/minimal-shelf-app/README.md)）：

| 对比项 | 未做冷热分账的项目 | 接入 `caelora-sdd` 后的项目 |
| --- | --- | --- |
| **开局读取内容** | 翻阅数千行历史任务长清单与整个源码目录，顺带读入已完结的书目初始化旧记录。 | 读取短门牌、[规格索引](examples/minimal-shelf-app/docs/spec/index.md)、[一页借阅模块卡](examples/minimal-shelf-app/docs/spec/modules/loan-desk.md)（45 行）与[当前在途任务卡](examples/minimal-shelf-app/tasks/active/overdue-fee.md)。 |
| **历史旧记录处理** | 与当前待办混在同一文件，每轮重复加载。 | 留在[`tasks/history/init-catalog.md`](examples/minimal-shelf-app/tasks/history/init-catalog.md)，本次修复直接跳过。 |
| **代码读取与收尾** | 靠全文检索猜测计费规则位置。 | 从模块卡直接定位 [`src/loan_desk.py`](examples/minimal-shelf-app/src/loan_desk.py) 中的 `overdue_fee`，改完运行 `gate` 检查后收工。 |

## 目录结构说明

### 1. 本仓库内容目录

```text
caelora-sdd/
├── README.md / README.en.md              # 中英双语项目说明与 CLI 参考手册
├── LICENSE                               # MIT 开源许可证
├── assets/                               # 纯矢量深浅双底厂牌顶栏图
├── skills/
│   └── caelora-sdd/                      # 标准自包含 AI Skill 目录（可直接放入客户端技能目录）
│       ├── SKILL.md                      # 按需加载的技能指令（初始化、建卡、整理决策、运行审计）
│       ├── scripts/
│       │   └── caelora_sdd.py            # Python 3.9+ 标准库单文件引擎（init / audit / gate / uninstall）
│       └── templates/                    # 6 份初始化与建卡静态模板（平时不占常驻上下文）
│           ├── snippet-zh.md             # 中文项目短门牌模板（5 行）
│           ├── snippet-en.md             # 英文项目短门牌模板（7 行）
│           ├── spec-index.md             # 规格总索引模板（上限 60 行）
│           ├── spec-decisions.md         # 跨模块现行决策账模板（上限 120 行）
│           ├── spec-module.md            # 单页模块规格卡模板（上限 80 行）
│           └── tasks-ledger.md           # 在途任务薄表、排障笔记与经验记录模板
├── examples/
│   └── minimal-shelf-app/                # 图书借阅逾期计费虚构示例工程（含已初始化的门牌与规格卡）
└── tests/
    └── test_caelora_sdd.py               # Python unittest 离线回归测试集（34 项用例）
```

### 2. 目标项目执行 `init` 后的 SDD 目录（热区 vs 冷区）

```text
your-project/
├── AGENTS.md                             # [热区 · 常驻] ≤ 25 行短门牌（仅有 CLAUDE.md 的老项目则直接写入 CLAUDE.md）
├── CLAUDE.md                             # [热区 · 桥接] 默认写入 @AGENTS.md，避免维护双份说明
├── .caelora/
│   ├── caelora_sdd.py                    # [工具 · 随仓提交] 零依赖本地检查脚本（带版本与 SHA-256 校验头）
│   ├── manifest.json                     # 安装记录（供 uninstall 精确还原）
│   └── baseline.json                     # 可选：老项目执行 audit --save-baseline 后生成的存量问题基线
├── docs/
│   ├── spec/
│   │   ├── index.md                      # [热区 · 必读] 现行模块规格索引（≤ 60 行）
│   │   ├── decisions.md                  # [热区 · 必读] 现行跨模块决策账（≤ 120 行，编号递增不复用）
│   │   ├── modules/                      # [热区 · 按需读] 单模块一页规格卡（每卡 ≤ 80 行，改哪个模块读哪张）
│   │   └── history/                      # [冷区 · 归档] 被新方案替代的历史旧决策，日常不读取
│   └── plans/                            # 跨模块较大改动的临时实施计划，完工提炼进规格卡后归档
└── tasks/
    ├── todo.md                           # [热区 · 薄表] 当前待办导航（≤ 60 行）
    ├── active/                           # [热区 · 按需读] 当前正在推进的短任务卡
    ├── history/                          # [冷区 · 归档] 已完结任务卡与老项目整份迁入的旧清单，日常不读取
    ├── debug.md                          # 可复现故障现象与验证记录
    └── lessons.md                        # 高频踩坑备忘（过时条目及时清理）
```

## 快速上手

### 1. 初始化新项目或现有项目（三条命令）

克隆或下载本仓库后，将 `../my-project` 替换为你的目标项目路径：

```sh
python3 skills/caelora-sdd/scripts/caelora_sdd.py init --root ../my-project --lang zh
cd ../my-project
python3 .caelora/caelora_sdd.py gate
```

- **Windows 环境**：将 `python3` 换为 `py -3`（例如 `py -3 .caelora/caelora_sdd.py gate`）。
- **团队共享**：把生成的 `.caelora/caelora_sdd.py`、门牌文件与 `docs/spec/`、`tasks/` 一并提交到项目仓库，协作者拉取代码后无需安装 Skill 即可运行 `gate`。

### 2. 安装为编码智能体 Skill（可选，用于辅助建卡与审计）

如果希望智能体在对话中按模板帮你初始化 SDD、撰写模块规格卡或整理决策账，可将 [`skills/caelora-sdd/`](skills/caelora-sdd/) 放入客户端的技能目录，或使用技能安装工具：

```sh
npx skills add KaGaMi16/caelora-sdd
```

`SKILL.md` 仅在「初始化 SDD、新建或更新模块规格卡、整理决策账、运行 SDD 规格审计」时按需加载；日常单点修错别字、普通 `git commit` 或一般概念问答不会加载完整技能正文。

### 3. 存量老项目渐进接入（不让模型烧额度总结旧账）

如果老项目里已经有几百 KB 的历史 `todo.md` 或大量旧文档断链：

```sh
# 1. 在项目内初始化 SDD 目录与检查脚本
python3 skills/caelora-sdd/scripts/caelora_sdd.py init --root ../legacy-project --lang zh
cd ../legacy-project

# 2. 若有超长旧任务清单，直接整份原样移入归档目录（不要让智能体逐行阅读或摘要旧文件）
# mv todo.md tasks/history/legacy-todo.md

# 3. 先查看现有问题，再将历史存量告警写入基线，后续只拦截新增退化
python3 .caelora/caelora_sdd.py audit
python3 .caelora/caelora_sdd.py audit --save-baseline
```

需要撤出时，在项目根目录运行 `python3 .caelora/caelora_sdd.py uninstall`，即可移除注入的门牌标记块与未改动的检查脚本，不会删除你编写的规格与任务文档。

## CLI 命令与检查码参考

### 子命令与常用参数

| 命令 | 主要用途 | 常用参数 |
| --- | --- | --- |
| `init` | 初始化 SDD 目录、自适应写入短门牌并安装 `.caelora/caelora_sdd.py` | `--root <dir>`、`--lang en\|zh`（默认 `en`）、`--no-claude-bridge`、`--upgrade` |
| `audit` | 扫描工作目录的规格行数上限、本地断链、决策重号与未归档完结卡 | `--root <dir>`、`--strict`、`--save-baseline`、`--max-findings 15`、`--all`、`--json` |
| `gate` | 提交前门禁：含 `audit` 全部检查 + Git 暂存区一致性 + 超大文件 + 常见凭证格式体检 | `--root <dir>`、`--worktree`（暂存前检查工作区）、`--strict`、`--quiet`、`--all`、`--json` |
| `uninstall` | 移除注入的门牌标记块与未修改的 `.caelora/caelora_sdd.py`，保留业务与规格文档 | `--root <dir>` |

- **扫描范围说明**：工作目录扫描与 `audit` 默认跳过 `.venv`、`venv`、`env`、`node_modules`、`vendor`、`dist`、`build`、`target` 等依赖和构建目录；Git 模式下的 `gate` 会检查全部已暂存文件；非 Git 目录运行 `gate` 会自动回退为工作目录检查。
- **退出码约定**：`0` 检查通过；`1` 存在错误（或 `--strict` 下存在告警）；`2` 参数错误、Python 版本低于 3.9 或路径/软链越出项目根目录；`3` 内部执行失败。

### 检查规则码一览

| 规则码 | 级别 | 触发条件 |
| --- | --- | --- |
| `CAELORA_E001_INDEX_MISMATCH` | `error` | Git 暂存区内容与当前工作区文件不一致（防漏 `git add` 提交半成品） |
| `CAELORA_E002_OUTSIDE_ROOT` | `error`（退出码 `2`） | 软链或 Markdown 相对链接越出项目根目录（仅报源文件路径与行号，不回显越界目标） |
| `CAELORA_E003_BROKEN_LINK` | `error` | Markdown 本地相对路径链接指向不存在的文件 |
| `CAELORA_E004_DUPLICATE_DECISION` | `error` | `docs/spec/decisions.md` 标题或表格首列出现重复的 `DEC-xxx` 编号 |
| `CAELORA_E005_LARGE_FILE` | `error` | 暂存或工作区存在超过 50 MB 的大文件 |
| `CAELORA_E006_SECRET_PATTERN` | `error` | 命中常见私钥头或高危访问令牌格式（零原文回显） |
| `CAELORA_E007_LONG_CARD` | `warning` | `index.md`（>60 行）、`decisions.md`（>120 行）、模块卡（>80 行）或 `todo.md`（>60 行）超出篇幅上限 |
| `CAELORA_E008_ARCHIVE_ACTIVE` | `warning` | `tasks/active/` 中存在状态已标为完结的任务卡，或同时在途卡片超过 5 张 |
| `CAELORA_E009_INVALID_PROJECT_DATA` | `error` | 非 UTF-8 编码的 Markdown 文件、损坏的标记块或损坏的 `.caelora/` 元数据 JSON |
| `CAELORA_E010_CHECK_FAILED` | `error`（退出码 `3`） | Git 子命令或内部检查异常中止 |

## 运行本地测试

在本仓库根目录执行：

```sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

## 关于 `VECTOR / CAELORA` 与运行条件说明

`VECTOR / CAELORA` 是 `VECTOR` 旗下的开源工具与轻量工程方法子厂牌（取拉丁语铜版雕刀 *Caelum* 与分寸 *Ora*），专注于发布结构克制、可独立运行、无需绑定重型平台的开发者工具与智能体技能包。

- **本地零遥测**：本仓库的 Python 检查脚本与静态 Markdown 模板纯本地运行，零遥测、零静默联网检查更新、无需注册云账号。
- **网络与模型条款**：通过网络克隆仓库或使用 `npx skills add` 安装技能时需要正常联网；在编码客户端中与大模型的对话遵循你所选客户端与模型服务商的隐私及计费条款。凭证格式检查覆盖一组常见密钥模式，适合作为提交前的快速本地体检。

本项目基于 [MIT 许可证](LICENSE) 开源。
