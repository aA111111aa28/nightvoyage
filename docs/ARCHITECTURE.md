# 架构与扩展指南（v2.4.0）

这份文档给「想改夜航、想加插件」的人看。先读这一页，再打开对应文件；不需要先读完几千行源码。

## 1. 一页看懂

夜航是一本**存在本机的世界书**：一个 Streamlit 前端 + 一个纯 Python 引擎 + 一套独立存档。

```
浏览器 / 原生 WebView2 窗口
        │  本机 HTTP（127.0.0.1，仅本机）
        ▼
run_desktop.py ── 启动/守护 ──► Streamlit (app_world.py)
                                   │
                 ┌─────────────────┼──────────────────┐
                 ▼                 ▼                  ▼
          world_core.py     conversations.py     script_store.py
          世界 / 回合 / 判定   每场对话的存档与合并   剧本与四项权限
                 │                 │
                 ├── world_map.py      多层向量地图（地形/气候/政区/路线）
                 ├── world_audit.py    创作草稿审查与发布数据组装
                 ├── plugin_registry.py 八个官方插件的登记表
                 ├── memory.py + spatial_memory/  事件溯源记忆
                 ├── humanizer.py / llm_connector.py  文风与在线模型
                 └── data/  所有存档（世界、对话、剧本、社区）
```

| 层 | 文件 | 负责什么 |
|---|---|---|
| 页面 | `app_world.py` | 八个入口的页面函数、场景四栏、主题注入、问答与表单 |
| 版式 | `static/world/book.css` | 书页 / 报纸视觉、四栏 CSS、入场动画与性能约束 |
| 启动 | `run_desktop.py` + `desktop_host/` | 只起本机服务，只用自带原生 WebView2 窗口；**不再调用浏览器** |
| 引擎 | `world_core.py` | 世界状态、D20 判定、回合、旅行、时间、记忆、插件开关 |
| 对话 | `conversations.py` + `script_store.py` | 七步创建对话、主书 + DLC 增量合并、独立存档、剧本权限 |
| 地图 | `world_map.py` | 四层节点图、路径、探索点亮 |
| 插件 | `plugin_registry.py` | 插件 id / 名称 / 能力键 / 默认开关（唯一登记处） |
| 审核 | `world_audit.py` + `community.py` + `content_forge.py` | 草稿审查、社区条目、单框内容拆分 |
| Android | `android/` | 独立 WebView 壳 + 离线 SPA（`assets/www/`） |

## 2. 页面是怎么画出来的

`app_world.py` 的入口只有一个：

1. `SS.page` 记住当前页面（默认 `hall`）；
2. `PAGES` 表把页面名映射到 `page_*` 函数；
3. `sidebar_nav()` 画左侧目录，`topbar()` 画报头，`_book_motion()` 挂上页面切换的「铺纸」与入场一次性的动效标记；
4. 最后 `PAGES[SS.page]()` 画当前页；任何异常都会被兜底成「这一页没能画出来」，不碰存档。

加一个页面：写一个 `page_xxx()`，把 `("xxx", "中文名", "一字")` 加进 `NAV`，再把 `"xxx": page_xxx` 加进 `PAGES`。侧栏、顶栏和路由会自动接上。

### 样式在哪里

- 大段样式全部在 `static/world/book.css`，一个文件从上到下是：基础变量 → 旧版书页基础 → **The Printed Book** 覆盖层 → 四栏场景 → 动效与性能。每个大段都有注释标题。
- Streamlit 的静态服务对 `.css` 返回 `text/plain`，浏览器会拒绝 `<link rel=stylesheet>`；所以 `app_world._book_styles()` 读取该文件后**内联注入**（读一次并缓存），少量用户偏好（高对比 / 大字号 / 减弱动效）由 `_ui_prefs_css()` 在最后覆盖。
- 页面里只写**结构**和**样式钩子**（如 `st.container(key="sc-status")` 生成 `.st-key-sc-status`）；不给每段文字写内联颜色。改配色先改 `book.css` 顶部的变量。

### 场景四栏

场景页（`page_scene`）的 DOM 钩子固定：

| key | 位置 | 内容 |
|---|---|---|
| `sc-deck` | 三列容器 | 角色状态+日志 / 对话框+输入栏 / 地图+骰子与选项 |
| `sc-status` / `sc-log` | 第 2 栏上 / 下 | 角色状态、物品、队伍；日常 / 战斗自动日志 |
| `sc-dialog` / `sc-input` | 第 3 栏上 / 下 | 聊天 iframe 与输入表单 |
| `sc-mapbox` / `sc-roll` | 第 4 栏上 / 下 | 地图四层与已发现地点；骰子动画、命运骰、5 个选项 |

日志与选项的逻辑是纯函数（`_scene_in_combat`、`_scene_log_html`、`_scene_ai_options`、`_dice_roll_html`），都在 `app_world.py` 的「对话场景四栏」一节，并由 `tests/test_scene_deck.py` 覆盖。

## 3. 加一个官方插件（三步）

1. **登记**：在 `plugin_registry.py` 的 `PLUGINS` 里加一条：

   ```python
   {"id": "weather", "name": "天气", "cap": "weather", "default": True,
    "desc": "让每个地点有自己的天气，雨天检定更难。"}
   ```

   `id` 用小写英文；`default: False` 表示旧存档升级时默认关闭（`voice` 就是这样）。
2. **行为**：在 `world_core.py` 里实现它，用 `self.plugin_enabled("weather")` 或 `self.plugins()` 判断开关；需要跨回合状态就写进世界存档的既有文件或自己的 JSON，不要另起一个全局状态。
3. **界面（可选）**：放图标到 `static/world/icons/weather.svg`（也支持 `.png` / `.webp`）；没有图标时界面自动显示罗马数字书页框。场景开关与面板由现成的插件列表渲染，一般不用改 `app_world.py`。

Android 的 SPA 不共享 Python 引擎，若要手机也支持新插件，需要同步改 `android/.../www/app.js` 的 `PLUGINS` 列表与对应逻辑（见该文件顶部注释）。

## 4. 加一层插件 · 改一个规则

- **判定**：`world_core.check_mode / roll_check / check_dc`；三属性与难度线都在这一节，改这里即可影响全流程。
- **旅行与地图**：`world_core._attempt_travel` 只允许已点亮地点；`world_map.path_between` 决定一程几步。改变规则先看 `tests/test_v2.py` 与 `tests/test_scene_deck.py` 里对未解锁地点的断言。
- **对话存档**：每场对话在 `data/conversations/<conv-id>/`，写入只经 `conversations.create_conversation`、`engine_for`、`update_after_turn`；不要在页面里直接改 JSON。
- **剧本**：`script_store.py` 管增删改与四项权限；它必须挂在一本世界书下（主书或 DLC）。

## 5. 桌面启动（为什么不弹浏览器）

`run_desktop.py` 只做四件事：准备目录 / 单实例 / 起本机 Streamlit / 等健康后启动 `_internal/window/NightVoyageWindow.exe`。窗口壳用 C# WinForms + Microsoft Edge WebView2，不经过 `pythonnet` / `pywebview`，**没有回退到 Edge 或默认浏览器的路径**（`tests/test_desktop_launcher.py` 有断言）。如果缺窗口程序或窗口异常退出，启动器会弹窗报错并记录 `data/launcher.log`，不会偷偷开浏览器。

说明：它是原生窗口，但渲染内核仍是系统的 **WebView2**（Windows 10/11 自带），所以不需要额外浏览器窗口，也无需安装完整 Edge。Windows 10 若提示缺少 WebView2 Runtime，安装微软官方 Evergreen Runtime 即可。

## 6. 性能约定

- 页面切换的入场动画（逐字、钢笔）**每次会话只播一次**：脚本给 `<html>` 加 `nv-rest` 后，`.ch` 不再重建动画；整页不再做位移 / 缩放。
- 铺纸遮罩只做 `clip-path` 展开 + 透明度淡出，不加 `blur` / `filter` / `box-shadow`；新页面就位后立即淡出。
- 悬停 / 按下只改 `transform` 与颜色；不在无限动画里改阴影或滤镜。
- Streamlit 的运行指示器隐藏；重跑时不再触发文字逐字动画。

## 7. 构建与验证

```bash
# 开发（只起服务，不开窗）
DND_NO_BROWSER=1 DND_PORT=8617 python -m streamlit run app_world.py --server.port=8617 --server.headless=true --server.address=127.0.0.1
# 测试
python -m pytest -q
# Windows 打包（PyInstaller；data/ 不进包）
python -m PyInstaller --noconfirm --clean run_desktop.spec
# Android 构建见 docs/ANDROID-BUILD.md（手工 aapt2/javac/d8/apksigner）
```

具体产物大小与校验值见根 [README.md](../README.md)；发布流程见 [docs/RELEASE-AUDIT.md](RELEASE-AUDIT.md)。任何上传 / 发布都先经维护者明确同意。
