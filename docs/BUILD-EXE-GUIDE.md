# 打包成 Windows 独立窗口 exe（PyInstaller 实操指南）

> 目标：双击直接打开独立窗口（WebView2），不调起浏览器，也不用装 Python、不用开命令行。
> 适用环境：Windows 10/11 64 位；在仓库根目录操作；依赖装在项目虚拟环境（下面用 `.venv` 代称）。

## 一、先确认三件事

1. `.venv` 里 Streamlit、pywebview 能跑：`.venv\Scripts\python.exe -m pip install -r requirements.txt`。
2. 仓库根目录有 `run_desktop.py`（桌面启动器）与 `run_desktop.spec`（打包配置）。
3. 运行机装有 WebView2 Runtime（Windows 11 自带；Windows 10 可装 Microsoft Edge WebView2 Evergreen Runtime），打包机与运行机同为 64 位 Windows。

## 二、四条命令

```powershell
# 在仓库根目录
# 1) 装依赖与打包器（只装一次）
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -U pyinstaller

# 2) 打包（干净模式；先关掉旧的 dist exe 与占用端口的源码实例）
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean run_desktop.spec

# 3) 试跑：直接双击 exe，会打开「夜航 · 世界书」原生窗口（默认端口 8603）
.\dist\夜航世界书\夜航世界书.exe

# 4) 分发：整个文件夹打 zip，不能只发 exe
Compress-Archive -Path 'dist\夜航世界书' -DestinationPath 'dist\夜航世界书-Windows.zip' -Force
```

产物：`dist/夜航世界书/夜航世界书.exe`，必须连 `_internal/` 一起分发。当前维护者用 1.0.4 源码构建的单文件是 31,554,320 字节，整目录约 4,734 个文件 / 276,389,016 字节（约 263.6 MB）；打成 `NightVoyage-Worldbook-Windows-1.0.4.zip` 为 124,584,648 字节（约 118.8 MB；不同依赖版本会浮动）。

验收可用环境变量：`DND_PORT=8619` 换端口、`DND_NO_BROWSER=1` 只起本地服务不开窗、`DND_SMOKE_SECONDS=30` 自动关窗、`DND_SPLASH_MIN=6` 启动封面至少停留秒数（自动化冒烟用）。

## 三、`run_desktop.spec` 与启动器已处理好的事

| 事项 | 做法 |
| --- | --- |
| 隐藏命令行黑窗 | `console=False` |
| 把应用与引擎打进包 | `app_world.py`、`world_core.py`、`world_audit.py`、`guide_content.py`、`community.py`、`humanizer.py`、`llm_connector.py`、`local_settings.py`、`content_forge.py`、`src/`、`.streamlit/`。`app_world.py` 作为数据文件读入，PyInstaller 不会自动分析它 import 的本地模块，应用层本地模块必须逐一列进 `datas` |
| 场景图与封面随包 | `docs/world/art/ui`、`docs/world/art/cover` 整目录；运行时从 `_MEIPASS` 读 |
| 浅色主题与说明书素材随包 | `static/` 整目录（`theme.css`、5 套 OFL 字体、8 张公有领域新艺术装饰图、`static/world/guide/` 手册配图与 PDF、`static/world/app.ico`、品牌封面 `cover.jpg` / `splash.jpg` / `emblem.png` / `icon.png` 与启动页 `splash.html`） |
| Streamlit 静态资源与元数据 | `collect_all("streamlit")` + `copy_metadata("streamlit")`，否则 404 或起不来 |
| WebView 依赖 | `collect_all` 收 `webview`、`pythonnet`、`clr_loader`，并 `copy_metadata("pywebview")` / `copy_metadata("pythonnet")`；`webview\lib\runtimes\win-x64\native\WebView2Loader.dll` 随包 |
| 内容工坊 PDF 读取 | `collect_all("pypdf")` + `copy_metadata("pypdf")`；不打包时 `.txt/.md/.json` 仍可用，但上传 PDF 会提示缺 pypdf |
| 独立窗口 | `run_desktop.py` 先起子进程 `--server-only` 跑 Streamlit（只监听 127.0.0.1，日志写 `data/server.log`）；pywebview（`gui="edgechromium"`）先加载启动封面 `static/world/splash.html`，轮询 `/_stcore/health` 成功并停留 `DND_SPLASH_MIN`（默认 1.1 秒）后切到 1440×920 的应用；关窗即停子进程。不再调用系统浏览器 |
| 单实例 | 命名互斥量 `Local\NightVoyageWorldbook`；重复启动弹出系统提示框，不重复开服务 |
| 无控制台时的标准流 | windowed 模式下 `sys.stdout/stderr` 无效；`_ensure_std_streams()` 把它们重定向到 `data/headless.log`，避免 headless 模式抛 `[Errno 22] Invalid argument` |
| 存档落在 exe 旁 | `world_core.DATA_ROOT` 在 frozen 下取 `Path(sys.executable).parent`，不会写进临时目录 |
| 窗口图标 | `icon="static/world/app.ico"`（16–256 多尺寸） |

## 四、验证清单（打包后必做）

- [ ] 双击 exe，5~12 秒内出现「夜航 · 世界书」原生窗口：先显示「夜航 / Nightvoyage」启动封面，本地服务就绪后自动切到空书架大厅（没有浏览器地址栏 / 标签栏）。
- [ ] 世界大厅显示空书架：WORLDS 00、LOCATIONS 0、MODULES 00、PLUGINS 07；下方有空书架引导卡。
- [ ] 规则页只有「核心 D20」一套规则。
- [ ] 新手教程页 7 步、进度 0/7，第 1 步提示图正常加载；「使用示例世界」可把《雾港纪事》填进创作页。
- [ ] 说明书页 12 章、配图与 PDF 下载按钮正常（`static/world/guide/夜航世界书-使用说明书.pdf`）。
- [ ] 创作页内容工坊可展开：粘贴一段带「世界名 / 角色 / 规则书 / 模组」的文本 → 解析并预览 → 填表或勾选确认后一键发布整套跑团包；上传一个含文字层的 PDF 也能解析出内容。
- [ ] 创作一本带文字 / 图片地图的世界书 → 审阅 → 发布 → 进场说一句话（离线也能出旁白）。
- [ ] 进入场景后 exe 同目录出现 `data/worlds/<world>/{world.db,events.jsonl,memories.jsonl,scene.jsonl,plugins.json}`，`data/server.log` 无报错。
- [ ] 关掉窗口再开，回合与记忆还在。
- [ ] 再次双击 exe 时弹出「已经在运行中」提示，不会起第二个服务。
- [ ] 把整个 `夜航世界书/` 文件夹拷到另一台没装 Python 的 Windows 机器（有 WebView2），双击仍能跑。

## 五、常见坑

| 现象 | 原因与处理 |
| --- | --- |
| 双击闪退 / 弹脚本异常 | 看 exe 同目录 `data/server.log` 与 `data/headless.log`；最常见是缺 `_internal/` 或杀毒拦截 |
| 窗口白屏或打不开 | 缺 WebView2 Runtime（Win10 装 Evergreen Runtime），或端口被占：设 `DND_PORT=8613` 后重试 |
| 启动报 `ModuleNotFoundError: guide_content` / `world_audit` / `content_forge` | `run_desktop.spec` 的 `datas` 漏了该模块；补 `("guide_content.py", ".")`、`("world_audit.py", ".")`、`("content_forge.py", ".")` 后重打 |
| 上传 PDF 报「读取 PDF 需要 pypdf」 | `run_desktop.spec` 漏了 `collect_all("pypdf")`；补进包列表与 metadata 后重打 |
| windowed 下 headless 模式报 `[Errno 22] Invalid argument` | `sys.stdout/stderr` 句柄无效；确认 `_run_streamlit()` 开头调用了 `_ensure_std_streams()` |
| 打包时 `PermissionError [WinError 32]`，文件是 `dist/.../data/...` | 旧 dist exe 还开着并占用存档；先停掉 `dist/夜航世界书/夜航世界书.exe` 再 `--clean` 重打 |
| 页面 404 / 白屏 + 控制台错误 | 漏了 `collect_all("streamlit")` 或 `copy_metadata` |
| `ModuleNotFoundError: pyarrow` | `collect_all("pyarrow")` 未生效，删 `build/` 重打 |
| 新手教程 / 说明书图片不显示 | 检查 `_internal/static/world/guide/` 与 `_internal/docs/world/art/ui/` 是否存在 |
| 首启动很慢（20 秒+） | one-dir 解包 + Streamlit 首次初始化；不要用 `--onefile`（首启更慢） |
| 安全软件报毒 | 未签名 PyInstaller exe 常见误报；正式分发建议买代码签名证书 |

## 六、隐私与合规提醒

- exe 里不含任何 API Key；Key 由用户在「我」页现填，默认只留在会话内存。
- 勾选「记住在这台电脑上」后写入 `%USERPROFILE%\.dnd_memory_engine\settings.json`，明文；公共电脑请勿勾选。
- 场景图与装饰素材来源见 [WORLD-ART-CREDITS.md](WORLD-ART-CREDITS.md)，代码与文档许可见根目录 [LICENSE](../LICENSE) / [LICENSE-DOCS](../LICENSE-DOCS)。
