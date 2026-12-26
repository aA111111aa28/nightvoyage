# 夜航 · 世界书 · NightVoyage Worldbook

**给 AI 装一个会记事、懂关系、能回放的海马体；也是一本可以走进去的世界书。**

[![License: MIT](https://img.shields.io/badge/code-MIT-2f6f5e?style=flat-square)](LICENSE)
[![Docs: CC BY 4.0](https://img.shields.io/badge/docs-CC%20BY%204.0-c95942?style=flat-square)](LICENSE-DOCS)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-b08a4f?style=flat-square)](pyproject.toml)
[![Tests: 170](https://img.shields.io/badge/tests-170%20passed-6fa98c?style=flat-square)](tests)
[![DSH Plugin](https://img.shields.io/badge/DSH-plugin-e4775e?style=flat-square)](dsh-plugin)
[![GitHub](https://img.shields.io/badge/GitHub-aA111111aa28%2Fnightvoyage-2f2a24?style=flat-square&logo=github)](https://github.com/aA111111aa28/nightvoyage)
[![Live Site](https://img.shields.io/badge/Pages-live-2f6f5e?style=flat-square&logo=githubpages)](https://aa111111aa28.github.io/nightvoyage/)
[![Release](https://img.shields.io/badge/release-v2.0.0-b08a4f?style=flat-square)](https://github.com/aA111111aa28/nightvoyage/releases/tag/v2.0.0)

> 这是「夜航」的开源版本：引擎、DSH 插件、桌面端、Android 端和网站全部放进同一个仓库，许可证是宽松的 MIT（代码）+ CC BY 4.0（文档与图片）。

---

## 这是什么

一个仓库，四件可以独立使用、也可以拼在一起的东西：

| 部分 | 位置 | 是什么 |
| --- | --- | --- |
| **空间记忆引擎** | [src/spatial_memory](src/spatial_memory) | 纯 Python 库：嵌套空间、实体、事件流水、单边双权重、可剪枝记忆树。零服务依赖，只用 pydantic |
| **夜航 · 世界书** | [app_world.py](app_world.py) / [app.py](app.py) | Streamlit 世界书应用 v2：主世界书 → DLC 世界书 → 剧本 → 对话；单框创作由 AI/本地拆成草稿；D20 自动检定、多层节点地图、记忆工作台、八插件与时间。离线规则可玩，填 Key 后接在线模型 |
| **DSH 插件** | [dsh-plugin](dsh-plugin) | 把引擎装进 DeepSeek Harness 的六个工具：status / remember / recall / relate / inspect / forget |
| **手机端** | [android](android) | 原生 WebView 壳 + 随包离线 SPA（不用 Streamlit），另可一键部署到 GitHub Pages |

桌面版用 **pywebview + WebView2** 做成独立窗口（不是浏览器标签页），Android 版是独立 APK（当前为 2.0.0，与桌面 v2.0.0 同步：八入口、独立对话存档、DLC 世界书、剧本、多层向量地图、时间与八个插件）。两边都出厂为空书架：没有内置世界书、剧本和角色，只保留 **核心 D20** 一套规则与八个官方插件。空书架怎么变出一局？在「创作」页选主世界书 / DLC 世界书 / 剧本 / 角色，把一段设定贴进大框，点「拆成草稿」；填了 Key 会先由 AI 拆栏，没有 Key 时本地规则兜底，预览里逐栏修改后再发布。

## 为什么不是「把聊天记录全塞进上下文」

大多数 AI 记忆方案的核心动作是：**存下整段历史，再整段塞回去**。夜航反过来做四件事：

| 机制 | 做法 | 你得到什么 |
| --- | --- | --- |
| **相对坐标空间树** | 空间只存相对父空间的 origin + yaw，世界坐标临时 compose，从不落库 | 任意层级的房间 / 区域 / 楼层 / 座标系可以自由重组，查询结果永远一致 |
| **单边双权重** | 一条无向边「(min(a,b), max(a,b))」里并排存「w_ab」与「w_ba」，允许不对称（0–10） | 「A 对 B 是 9，B 对 A 是 2」这种单相思、仇恨、敬畏能精确表达，不会双写矛盾 |
| **事件流水** | 每个动作一个事件，带「cause_ids」与「before/after」快照，只追加不修改 | 任意时刻可重放、可回滚、可审计；SQLite 坏了能按 JSONL 重建 |
| **记忆树剪枝** | 按主体所在空间的子树剪枝，再按权重、因果深度、时近与重要度打分，墓碑保留但不进上下文 | 需要时只取回少量高相关记忆，而不是把所有历史倒给模型 |

引擎 API、返回字段与统计项见 [docs/API.md](docs/API.md)；早期把 178 条长期记忆灌进引擎的实测记录见 [docs/ENGINE-MEMORY.md](docs/ENGINE-MEMORY.md)：**全量 6,370 tokens → 检索 190–440 tokens（省 93%–97%）**。

## 开源发布片

[![夜航开源发布片封面](docs/media/launch-poster.jpg)](docs/media/nightvoyage-open-source-1080p.mp4)

点击封面看成片：**86 秒 · 1920×1080 · 30fps**，原创配乐 + AI 配音，附带中文字幕文件。片子里把引擎的四个机制、世界书、DSH 插件和「全部开源」一次讲完；完整规格、字幕和 B 站投稿文案见 [docs/LAUNCH-VIDEO.md](docs/LAUNCH-VIDEO.md)。

## 截图

**创作页 v2：单框输入，拆成草稿后逐栏修改**

![创作页 v2](docs/world/ui-check/50-v200-create.png)

**对话页 v2：七步创建一场独立存档的对话**

![对话七步](docs/world/ui-check/51-v200-dialogue.png)

| 场景 v2（八插件 / 时间 / 五页签） | 第二回合（D20 与旁白） |
| --- | --- |
| ![场景 v2](docs/world/ui-check/52-v200-scene.png) | ![第二回合](docs/world/ui-check/53-v200-turn2.png) |

| 独立窗口启动画面 | v2.0.0 独立窗口大厅 |
| --- | --- |
| ![启动画面](docs/world/ui-check/32-exe-brand-splash.png) | ![v2 独立窗口大厅](docs/world/ui-check/54-v200-exe-hall.png) |

**v2.0.0 exe 里的对话页：空对话列表与七步向导入口**

![v2 exe 对话页](docs/world/ui-check/55-v200-exe-dialogue.png)

**Android 2.0.0（新）：**

| ![Android 大厅](docs/world/ui-check/56-v200-android-home.png) | ![Android 创作](docs/world/ui-check/57-v200-android-create.png) | ![Android 世界地图](docs/world/ui-check/58-v200-android-world-map.png) |
|---|---|---|
| ![Android 对话向导](docs/world/ui-check/59-v200-android-wizard.png) | ![Android 场景](docs/world/ui-check/60-v200-android-scene.png) | ![Android 记忆](docs/world/ui-check/61-v200-android-memory.png) |

> 安卓 2.0.0 为 WebView 壳 + 与 Pages 同一份离线 SPA，界面与桌面 v2.0.0 对齐：八入口导航、七步对话向导、DLC / 剧本、四层向量地图、时间与八个插件。

| 记忆工作台 | 高对比界面 |
| --- | --- |
| ![记忆工作台](docs/world/ui-check/44-v107-memory-workbench.png) | ![高对比界面](docs/world/ui-check/45-v107-me-contrast.png) |

> 这组截图来自 v2.0.0 浏览器源码版验收、v2.0.0 独立窗口冒烟（54 / 55）、Android 2.0.0 E2E（56–62）与 v1.0.5–v1.0.7 的界面偏好截图；旧版内置世界的截图不在公开仓库里。

## 快速开始

### 1. 引擎（Python 库）

需要 Python 3.11+。在仓库根目录：

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS / Linux: source .venv/bin/activate
pip install -e .
```

```python
from spatial_memory import ActionType, EntityType, World

w = World()
w.add_space("ship", z_interval=[0, 4])
w.spawn("me", EntityType.CHARACTER, "ship", visibility=True)
w.spawn("alice", EntityType.CHARACTER, "ship", visibility=True)

# alice 对 me 的信任是 9，me 对 alice 只有 3——单边双权重，允许不对称
event = w.perform(
    ActionType.INTERACT, "me", "alice",
    relations={"trust": {"ab": 9, "ba": 3}},  # 按 min/max 排序后，ab 是 alice→me，ba 是 me→alice
    tick=1,
)
w.remember(
    "m1", owner_id="me", subject_id="alice", space_id="ship",
    event_id=event.event_id, summary="alice 在雨夜递来一把伞",
)
hits = w.retrieve("me", space_id="ship", limit=5)
print(hits[0]["memory"].summary, hits[0]["score"], hits[0]["relation_weight"])
```

持久化用 `spatial_memory.persistence.SqliteStore`，具体字段与 JSONL 重建见 [docs/API.md](docs/API.md) 与 [dsh-plugin/bridge.py](dsh-plugin/bridge.py)。

### 2. 夜航 · 世界书（桌面端 / 网页端）

```bash
pip install -r requirements.txt
# 网页方式（开发调试）
streamlit run app_world.py
# 独立窗口方式（需要 WebView2 Runtime，Windows 10/11 一般已装）
python run_desktop.py
```

- **v2.0 结构**：**主世界书 → DLC 世界书（可选）→ 剧本（可选）→ 对话**。v1 的「模组」更名为「剧本」并必须挂在某本世界书下；不再有独立的规则页、模组页与插件页，规则是本书里的条目，八个插件开关按世界保存。
- **对话是唯一入口**：「对话」页上半是存档列表，下半是七步创建向导：主世界书 → DLC 世界书 → 剧本 → DLC 剧本 → 出场人物 → 叙述视角 → 对话存档名。留空自动编号（如「雾港纪事 001」）；同一本主书可以开任意多场互不干扰的对话，每场有独立的事件、记忆、物品、时间与地图解锁。删除对话会连同该对话目录一起移除。
- **D20 自动检定**：描述行动时引擎按关键词判定属性（体质 / 理智 / 声望），自动掷 d20 + 属性对抗难度（10 / 13 / 16），把点数、合计与成败写进场景里的骰子卡；失败扣对应属性，大失败再扣声望，属性归零可以休整恢复。行动里写「有优势 / 处于劣势」会掷两次取高 / 取低，骰子卡同时列出两次骰面。
- **多层节点地图**：默认有地形、气候、政区、路线四层，地点是节点、节点间有方向与距离；探索、抵达或提到某地会逐步解锁节点。作者可另填一段文字地图显示在地图面板上方；世界书详情页的「地图」标签可切换图层。
- **场景主栏**：顶部横幅显示世界名、地点、回合、时间（第几日 / 几点 / 季节）、剧本 / DLC 与在场角色；左栏角色卡与队伍；右栏现场 / 记忆 / 时线 / 物品 / 剧本五个页签。地图与移动在「地图」浮层，角色面板、八个插件与重开在「详情」浮层。记忆页签下方的**记忆工作台**可以改写正文、固定（不衰减、绕过权重与分数门槛）或归档（默认不进检索、可恢复）。
- **时间与旅行**：时间插件默认开启，第 1 日 08:00 初秋，每回合推进 10 分钟、每次旅行额外 15 分钟，30 天换季。写「去灯塔广场」或点地图 / 快捷行动中的地点，引擎按路线逐段推进，走完最后一格才抵达。
- **剧本与 DLC**：剧本有梗概、三幕、钩子、报酬、等级 / 人数 / 时长，以及四项权限（自定义开局 / 自建人物 / 额外 DLC 剧本 / 切换叙述视角）与可选 AI 校验。DLC 世界书是主书的增量补丁，同名内容以主书为准，不能单独开对话，但可以携带自己的剧本。
- **单框创作**：「创作」页只有四类：主世界书 / DLC 世界书 / 剧本 / 角色。把设定或团本贴进大框，点「拆成草稿」：有 Key 时先请 AI 拆栏，没有 Key 时本地规则拆分；草稿出现在可编辑的预览里，改好再发布。发布世界书前会先过本地或 AI 审阅。
- **离线可玩**：不填 API Key 也能创建世界、开对话、掷骰、写旁白、记事件、检索记忆并落盘；离线时旁白会回引玩家行动关键词与当前剧本。场景右上角显示「在线 · 模型叙事」或「离线 · 本地规则」。
- **在线叙事与可访问性**：在「我」页填 OpenAI 兼容的 Key，展开「高级 · 接口地址与模型」可改 Base URL 与模型名；Key 只留在当前会话或本机用户目录，不进入仓库，也不会被打包。INTERFACE 可切换奶油纸 / 高对比、标准 / 大号字、完整 / 减弱动效；任何页面异常会显示可恢复错误卡，不再整页白屏。
- **存档与导出**：「我」页可导出全部存档（.zip，包含 `worlds/`、`conversations/`、`scripts.json`、`community/items.json` 与 `profile.json`）或打开本机 data 目录；新手教程可一键用示例世界《雾港纪事》开第一局。
- **出厂空书架**：世界书、角色、剧本都由你在「创作」里写；新手教程里有一键示例《雾港纪事》可以照抄。旧版 v1 数据（含模组）会在读取时自动迁移为剧本。
- **数据在哪里**：Windows 版在 exe 同目录的 `data/`；源码运行在仓库根目录的 `data/`。世界书在 `data/worlds/<id>/`，剧本在 `data/scripts.json`，每场对话在 `data/conversations/<id>/`。

- **下载 Windows 独立窗口版**：[NightVoyage-Worldbook-Windows-2.0.0.zip](https://github.com/aA111111aa28/nightvoyage/releases/download/v2.0.0/NightVoyage-Worldbook-Windows-2.0.0.zip)（解压后运行 `夜航世界书/夜航世界书.exe`，需要 WebView2 Runtime）。

打包 Windows exe 见 [docs/BUILD-EXE-GUIDE.md](docs/BUILD-EXE-GUIDE.md)（PyInstaller onedir + pywebview；必须连 `_internal/` 一起分发）。

### 3. DSH 插件

插件把 `spatial_memory` 通过一个常驻 Python 桥接子进程暴露成六个 DSH 工具，数据落在 `${DSH_HOME}/spatial-memory/`（可用配置覆盖）：

| 工具 | 作用 |
| --- | --- |
| `spatial_memory_status` | 当前世界概况：空间、实体、事件、记忆、墓碑、边 |
| `spatial_memory_remember` | 写入一条记忆，自动建空间 / 实体并发一条带因果锚的事件 |
| `spatial_memory_recall` | 按主体视角 + 空间子树 + 权重 / 因果 / 关键词检索记忆 |
| `spatial_memory_relate` | 写入或增减单边双权重（0–10，可绝对值或增量） |
| `spatial_memory_inspect` | 查看空间、实体、关系、事件、记忆、审计或某时刻状态 |
| `spatial_memory_forget` | 给记忆打墓碑（保留审计链，不进检索） |

安装方式、配置项、调用示例与数据布局见 [dsh-plugin/README.md](dsh-plugin/README.md)。简单说：本地 link 插件、补一行 `cordis.patch.yml` 的 insert，然后重启 DSH；插件自带引擎副本，不依赖主仓库路径。

### 4. 手机端（Android / GitHub Pages）

- **在线体验**：[https://aa111111aa28.github.io/nightvoyage/](https://aa111111aa28.github.io/nightvoyage/)（仓库 Pages 工作流见 [.github/workflows/pages.yml](.github/workflows/pages.yml)）。网页版把世界和记忆存在浏览器 `localStorage`，不需要服务器。
- **Android APK**：WebView 壳 + 同样的离线 SPA，**2.0.0 与桌面 v2.0.0 同步**：八入口（大厅 / 世界书 / 角色 / 对话 / 创作 / 新手教程 / 说明书 / 我）、七步对话向导与独立对话存档、主世界书 + DLC 世界书增量补丁、剧本与四项权限、单框创作与本地/AI 拆分、多层向量地图（地形 / 气候 / 政区 / 路线）与按探索点亮的节点、时间（第 1 日 08:00 初秋，行动 +10 分钟、旅行 +15 分钟，30 天换季）、八个可开关插件（voice 默认关闭）、角色库、记忆工作台（改写 / 固定 / 归档）、D20 优势 / 劣势、界面偏好（高对比 / 大号字 / 减弱动效）、新手教程、说明书与本地存档全部离线可玩；支持系统返回键、文件选择、原生流式对话与备份。未签名包为 `dist/NightVoyage-Worldbook-Android-2.0.0-unsigned.apk`（14,667,394 字节，versionCode 6 / versionName 2.0.0，SHA-256 `5c4a6beb076e837b88d1b47b2f3c106d895e9afc363d335b7303ff2eab7627f9`），在本地用 `一键签名安卓.bat` 选密钥库并输入口令即可生成可安装包（密钥不在仓库里）；已签名的 1.0.4 仍保留在 [v2.0.0 Release](https://github.com/aA111111aa28/nightvoyage/releases/tag/v2.0.0) 作为回退，GitHub Pages 网页版同步为 2.0.0。工具链与手工打包步骤见 [docs/ANDROID-BUILD.md](docs/ANDROID-BUILD.md)。
- **手机上玩**：不需要联网也能建世界、写模组、开关插件、掷 D20、看记忆与时间线；填模型 API Key 后解锁在线叙事。内容工坊（导入剧本 / PDF 与 AI 帮写）目前只在桌面版；手机「创作」页支持单框手写与拆成草稿（填 Key 时走原生桥 AI 拆栏，无 Key 本地规则兜底）。

## 仓库结构

```text
.
├── src/spatial_memory/        # 通用空间记忆引擎（Python 包）
├── tests/                     # 170 项 pytest 回归；示例世界只存在于 tests/sample_world_source.py
├── app_world.py               # 夜航·世界书 Streamlit 应用 v2（世界书 / 对话 / 场景 / 创作 / 教程 / 说明书）
├── app.py                     # 早期记忆引擎测试面板
├── content_forge.py           # 单框创作：原文由 AI 或本地规则拆成世界书 / 剧本 / 角色草稿
├── world_map.py               # 多层向量节点地图：节点 / 边 / 图层 / 路径 / 解锁
├── script_store.py            # 剧本仓库（data/scripts.json）：权限、DLC 兼容、AI 校验
├── conversations.py           # 对话：主书 + DLC + 剧本 + 人物 + 视角，独立目录与引擎
├── game_loop.py / world_core.py / world_audit.py / community.py / humanizer.py / llm_connector.py
├── run_desktop.py             # Windows 独立窗口启动器（pywebview + 子进程 Streamlit）
├── run_desktop.spec           # PyInstaller 打包配置
├── dsh-plugin/                # DeepSeek Harness 插件（Node 工具层 + Python 桥 + 引擎副本）
├── android/                   # Android WebView 壳 + assets/www 离线 SPA + 构建/签名脚本
├── static/world/              # 奶油纸纹、品牌封面、图标、字体、说明书 PDF 与配图
├── docs/                      # API、世界书、打包、Android、素材来源、实测记录、截图
├── scripts/                   # golden_demo.py、bench_100k.py、build_guide_pdf.py
└── licenses/                  # 字体 OFL 原文
```

## 测试与基准

```bash
# 引擎 + 应用回归（170 项）
pip install -r requirements.txt
pip install pytest
pytest -q

# DSH 插件（Node 内置测试器；端到端用例会实际调用 Python 桥）
node --test dsh-plugin/test/plugin.test.mjs

# 10 万事件基准（生成 / 回放 / 落库 / 重建 / 检索）
python scripts/bench_100k.py --events 100000
```

- 测试夹具：`tests/conftest.py` 会把 `tests/sample_world_source.py` 中保留的示例世界注入到 `test_world` / `test_community` / `test_humanizer` / `test_d20` / `test_memory_workbench`，所以产品仓库是空书架、回归测试仍覆盖多世界逻辑。
- 插件端到端：真实启动 `dsh-plugin/bridge.py`，覆盖写入、检索、权重不对称、墓碑、关闭重开、SQLite 损坏后的 JSONL 重建。
- 当前工作副本：170 项 pytest 全绿（含 tests/test_v2.py 的 5 条 v2 专项）；插件 4 项 node 测试全过。

## 文档

| 文档 | 内容 |
| --- | --- |
| [docs/API.md](docs/API.md) | World / MemoryTree / RelationGraph / EventLog / SQLite 持久化 / 配置 |
| [docs/ENGINE-MEMORY.md](docs/ENGINE-MEMORY.md) | 把长期记忆装进引擎的实测：6,370 → 190–440 tokens |
| [docs/WORLDBOOK.md](docs/WORLDBOOK.md) | v2 世界书应用：主书 / DLC / 剧本 / 对话、多层地图、八插件、记忆工作台、存档与边界 |
| [docs/CONTENT-FORGE.md](docs/CONTENT-FORGE.md) | 单框创作：原文拆分、AI / 本地草稿、预览修改与发布 |
| [docs/API-KEY-CHECKLIST.md](docs/API-KEY-CHECKLIST.md) | 填 Key 的 30 秒自检清单与常见报错 |
| [docs/BUILD-EXE-GUIDE.md](docs/BUILD-EXE-GUIDE.md) | Windows 独立窗口 exe 打包与验收 |
| [docs/ANDROID-BUILD.md](docs/ANDROID-BUILD.md) | Android 手工工具链打包、签名与已知边界 |
| [docs/WORLD-ART-CREDITS.md](docs/WORLD-ART-CREDITS.md) | 字体、新艺术公有领域装饰、生成插画与品牌素材来源 |
| [dsh-plugin/README.md](dsh-plugin/README.md) | DSH 插件安装、配置、六个工具与数据布局 |
| [static/world/guide/夜航世界书-使用说明书.pdf](static/world/guide/夜航世界书-使用说明书.pdf) | 12 章带图 PDF 说明书 |

## 许可

- **代码**（Python、JavaScript、Java、HTML/CSS 等）：[MIT](LICENSE)。
- **文档与图片**（`docs/`、`static/world/guide/`、`static/world/cover.jpg`、`splash.jpg`、根 README 等）：[CC BY 4.0](LICENSE-DOCS)。
- **字体**：SIL Open Font License 1.1，原文在 [licenses/fonts](licenses/fonts)。
- **新艺术 / 工艺美术装饰图**：Alphonse Mucha、William Morris、Talwin Morris 的公有领域作品（详见 [docs/WORLD-ART-CREDITS.md](docs/WORLD-ART-CREDITS.md)）。
- **场景插画**：由本地 ComfyUI + DreamShaper 8 生成；模型权重不随仓库分发。商用前请自行确认模型许可与所在地法律。

## 安全与隐私

- 仓库不包含任何 API Key；`tests/test_local_settings.py` 里的 Key 是明显的假值。
- 在线叙事需要你在「我」页填自己的 Key；默认仅存于当前会话内存，勾选「记住在这台电脑上」才写入 `%USERPROFILE%/.dnd_memory_engine/settings.json`（明文，公共电脑请勿勾选）。
- Android 版把状态放在 WebView 的 `localStorage`；聊天请求只从手机直连你填写的模型 Base URL。
- 本软件按「现状」提供，不构成任何法律、商业或安全保证；完整免责声明见 [LICENSE](LICENSE)。

## 致谢

- [DeepSeek Harness](https://github.com/deepseek-ai) 的插件机制与本仓库的 DSH 插件；
- [Streamlit](https://streamlit.io/)、[pywebview](https://pywebview.flowrl.com/)、[Pydantic](https://docs.pydantic.dev/)；
- 开源字体 Noto Serif SC、Cinzel、Cormorant Garamond、Pinyon Script、IM Fell English；
- 所有把「AI 记住你」当成一个真问题的人。

**挑一本书，再走进去。**