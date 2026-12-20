# 夜航 · 世界书 · NightVoyage Worldbook

**给 AI 装一个会记事、懂关系、能回放的海马体；也是一本可以走进去的世界书。**

[![License: MIT](https://img.shields.io/badge/code-MIT-2f6f5e?style=flat-square)](LICENSE)
[![Docs: CC BY 4.0](https://img.shields.io/badge/docs-CC%20BY%204.0-c95942?style=flat-square)](LICENSE-DOCS)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-b08a4f?style=flat-square)](pyproject.toml)
[![Tests: 165](https://img.shields.io/badge/tests-165%20passed-6fa98c?style=flat-square)](tests)
[![DSH Plugin](https://img.shields.io/badge/DSH-plugin-e4775e?style=flat-square)](dsh-plugin)
[![GitHub](https://img.shields.io/badge/GitHub-aA111111aa28%2Fnightvoyage-2f2a24?style=flat-square&logo=github)](https://github.com/aA111111aa28/nightvoyage)
[![Live Site](https://img.shields.io/badge/Pages-live-2f6f5e?style=flat-square&logo=githubpages)](https://aa111111aa28.github.io/nightvoyage/)
[![Release](https://img.shields.io/badge/release-v1.0.7-b08a4f?style=flat-square)](https://github.com/aA111111aa28/nightvoyage/releases/tag/v1.0.7)

> 这是「夜航」的开源版本：引擎、DSH 插件、桌面端、Android 端和网站全部放进同一个仓库，许可证是宽松的 MIT（代码）+ CC BY 4.0（文档与图片）。

---

## 这是什么

一个仓库，四件可以独立使用、也可以拼在一起的东西：

| 部分 | 位置 | 是什么 |
| --- | --- | --- |
| **空间记忆引擎** | [src/spatial_memory](src/spatial_memory) | 纯 Python 库：嵌套空间、实体、事件流水、单边双权重、可剪枝记忆树。零服务依赖，只用 pydantic |
| **夜航 · 世界书** | [app_world.py](app_world.py) / [app.py](app.py) | Streamlit 世界书应用：内容工坊（导入剧本 / PDF / 模组、AI 帮写）、写世界、捏角色、D20 自动检定、进场叙事、记忆与时间线。离线规则可玩，填 Key 后接在线模型 |
| **DSH 插件** | [dsh-plugin](dsh-plugin) | 把引擎装进 DeepSeek Harness 的六个工具：status / remember / recall / relate / inspect / forget |
| **手机端** | [android](android) | 原生 WebView 壳 + 随包离线 SPA（不用 Streamlit），另可一键部署到 GitHub Pages |

桌面版用 **pywebview + WebView2** 做成独立窗口（不是浏览器标签页），Android 版是独立 APK。两边都出厂为空书架：没有内置世界书、模组和角色，只保留 **核心 D20** 一套规则与七个官方提示词插件。空书架怎么变出一局？创作页的 **内容工坊** 可以把剧本、设定集、PDF 或模组拆成「世界书 + 角色 + 规则书 + 模组」，也可以只写一句构想让 AI 起稿。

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

**独立窗口启动画面**

![启动画面](docs/world/ui-check/32-exe-brand-splash.png)

**空书架大厅（出厂状态）**

![世界大厅](docs/world/ui-check/42-v106-hall-empty.png)

| 新手教程 | 带图说明书 |
| --- | --- |
| ![新手教程](docs/world/ui-check/28-tutorial.png) | ![说明书](docs/world/ui-check/29-manual.png) |

| 场景主栏 | 记忆页签（分数 / 权重 / 回合） |
| --- | --- |
| ![场景与地图](docs/world/ui-check/41-v106-scene.png) | ![记忆](docs/world/ui-check/38-v105-memory.png) |

| 规则（只保留核心 D20） | 创作页（内容工坊后置） |
| --- | --- |
| ![规则](docs/world/ui-check/30-rules.png) | ![创作页](docs/world/ui-check/39-v105-create.png) |

| 内容工坊 · AI 帮写 | 内容工坊 · 导入与预览 |
| --- | --- |
| ![内容工坊 AI 帮写](docs/world/ui-check/34-forge-ai.png) | ![内容工坊导入预览](docs/world/ui-check/35-forge-import.png) |

| D20 优势检定 | 记忆工作台（固定 / 归档 / 改写） | 高对比界面 |
| --- | --- | --- |
| ![D20 优势检定](docs/world/ui-check/43-v107-dice-advantage.png) | ![记忆工作台](docs/world/ui-check/44-v107-memory-workbench.png) | ![高对比界面](docs/world/ui-check/45-v107-me-contrast.png) |

> 这些截图来自 Windows 独立窗口、浏览器源码版与 v1.0.5–v1.0.7 验收。旧版内置世界的截图不在公开仓库里。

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

- **不填 API Key 也能玩**：世界书、角色、D20 自动检定、事件、记忆、时线、离线旁白全部可用并落盘。
- **D20 自动检定**：描述行动时引擎按关键词判定属性（体质 / 理智 / 声望），自动掷 d20 + 属性对抗难度（10 / 13 / 16），把点数、合计与成败写进场景里的骰子卡；失败扣对应属性，大失败再扣声望，属性归零可以休整恢复。v1.0.7 起行动里写「优势 / 劣势」会自动掷两次取高 / 取低，骰子卡同时列出两次骰面；引擎 API 还支持指定属性与自定义难度（5–30）。
- **场景主栏**：现场 / 记忆 / 时线 / 物品 / 模组五个页签；记忆卡显示检索分、关系权重、回合与地点，时线按事件倒序；地图与移动在「地图」浮层，角色面板、插件与重开在「详情」浮层。记忆页签下方的**记忆工作台**可以改写正文、固定（不衰减、绕过权重与分数门槛）或归档（默认不进检索、可恢复）。
- **离线旁白回声**：离线时旁白会回引玩家行动里的关键词与当前模组，再拼地点氛围与 NPC 台词；场景右上角显示「在线 · 模型叙事」或「离线 · 本地规则」。
- **场景可用性**：行动框与快捷句在 1440×900 首屏内；回合数随行动从 1 递增；队伍为空这类 info 级入场提示不再弹窗，只有角色卡跨世界、模组挂错书等 warn 级冲突才弹「入场检查」；聊天锚定在本回合玩家动作而不是被滚到底截断；占位符直接写明 Enter 提交。
- **v1.0.7 记忆与可访问性**：记忆工作台支持改写 / 固定 / 归档；记忆流水对同一 id 追加更新，从 `memories.jsonl` 重建能带回编辑、固定、归档与墓碑状态；「我」页的 INTERFACE 可切换奶油纸 / 高对比、标准 / 大号字、完整 / 减弱动效，偏好写入用户目录、重启后保留；模型 Base URL 与模型名在「高级 · 接口地址与模型」里配置；任何页面异常会显示可恢复错误卡，不再整页白屏。
- **存档**：「我」页可导出全部存档（.zip）或打开本机 data 目录；新手教程可一键用示例世界《雾港纪事》开第一局。
- **填 Key 才接在线模型**：在「我」页的 MODEL 一段填 OpenAI 兼容的 Key，展开「高级 · 接口地址与模型」可改 Base URL 与模型名；Key 只留在当前会话或本机用户目录，不进入仓库，也不会被打包。
- **内容工坊**：在「创作」页上传或粘贴剧本、设定集、模组（`.txt` / `.md` / `.json` / `.pdf`，上限 8 MB），本地规则会拆成「世界书 + 角色 + 规则书 + 模组」；也可以选一种类型、写一句构想让 AI 起一份草稿（没有 Key 时走离线模板）。解析结果先预览，可分别填入表单修改，也可勾选确认后一键发布整套跑团包。详见 [docs/CONTENT-FORGE.md](docs/CONTENT-FORGE.md)。
- **出厂空书架**：世界书、角色卡、模组都由你在「创作」里写；新手教程里有一键示例《雾港纪事》可以照抄；也可以直接用内容工坊从现成团本开始。
- **数据在哪里**：Windows 版在 exe 同目录的 `data/`；源码运行在仓库根目录的 `data/`。删掉某个世界的 `data/worlds/<id>/` 等于重置那个世界。

- **下载 Windows 独立窗口版**：[NightVoyage-Worldbook-Windows-1.0.7.zip](https://github.com/aA111111aa28/nightvoyage/releases/download/v1.0.7/NightVoyage-Worldbook-Windows-1.0.7.zip)（约 119 MB；解压后运行 `夜航世界书/夜航世界书.exe`，需要 WebView2 Runtime）。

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
- **Android APK**：WebView 壳 + 同样的离线 SPA，**1.0.3 起为完整版，1.0.4 对齐桌面 v1.0.7 体验**：世界书六栏与可选地图、角色、核心 D20 自动检定（含优势 / 劣势，两次取高 / 取低）、场景记忆与时间线、**记忆工作台（改写 / 固定 / 归档）**、模组（三幕推进）、七个可开关插件（物品栏 / 地图 / 角色面板 / 世界输入 / 时线 / 动态视觉 / 人味语感）、物品栏、世界设定、**界面偏好（高对比 / 大号字 / 减弱动效）**、新手教程、说明书与本地存档全部离线可玩；支持系统返回键、文件选择、通过原生桥做在线流式对话与备份保存。当前 Release 可直接下载已签名安装包 [NightVoyage-Worldbook-Android-1.0.4.apk](https://github.com/aA111111aa28/nightvoyage/releases/download/v1.0.7/NightVoyage-Worldbook-Android-1.0.4.apk)（14,520,803 字节，约 14 MB，Android 7.0+；v2 / v3 签名，与 1.0.3 同一把密钥，可直接覆盖升级）。1.0.3 的签名包仍保留在 [v1.0.7 Release](https://github.com/aA111111aa28/nightvoyage/releases/tag/v1.0.7) 里作回退；GitHub Pages 网页版同步为 1.0.4。工具链与手工打包步骤见 [docs/ANDROID-BUILD.md](docs/ANDROID-BUILD.md)；Release 里的 APK 由仓库维护者用本机密钥签名（密钥不在仓库里）。
- **手机上玩**：不需要联网也能建世界、写模组、开关插件、掷 D20、看记忆与时间线；填模型 API Key 后解锁在线叙事。内容工坊（导入剧本/PDF 与 AI 帮写）目前只在桌面版，手机上用「创作」页手写世界书与模组。

## 仓库结构

```text
.
├── src/spatial_memory/        # 通用空间记忆引擎（Python 包）
├── tests/                     # 165 项 pytest 回归；示例世界只存在于 tests/sample_world_source.py
├── app_world.py               # 夜航·世界书 Streamlit 应用（世界书 / 场景 / 教程 / 说明书）
├── app.py                     # 早期记忆引擎测试面板
├── content_forge.py           # 内容工坊：导入剧本 / PDF / 模组，AI 帮写，四件套拆分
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
# 引擎 + 应用回归（165 项）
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
- 当前工作副本：165 项 pytest 全绿；插件 4 项 node 测试全过。

## 文档

| 文档 | 内容 |
| --- | --- |
| [docs/API.md](docs/API.md) | World / MemoryTree / RelationGraph / EventLog / SQLite 持久化 / 配置 |
| [docs/ENGINE-MEMORY.md](docs/ENGINE-MEMORY.md) | 把长期记忆装进引擎的实测：6,370 → 190–440 tokens |
| [docs/WORLDBOOK.md](docs/WORLDBOOK.md) | 世界书应用的页面、玩法、世界书六栏（含可选地图）、插件、记忆工作台、界面偏好、存档与边界 |
| [docs/CONTENT-FORGE.md](docs/CONTENT-FORGE.md) | 内容工坊：导入剧本 / PDF / JSON，AI 帮写，四件套预览与发布 |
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