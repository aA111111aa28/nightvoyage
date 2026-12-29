# 夜航 · 世界书 —— Android 版构建说明

Android 版不沿用桌面端的 Streamlit 进程，而是一个原生 WebView 壳 + 随包离线 SPA：
页面、字体、插画、说明书全部在 APK 内，无需联网即可开局（在线叙事可选）。
它也是 GitHub Pages 部署的网站本体（`android/app/src/main/assets/www`）。

## 1. 目录结构

```text
android/
  app/src/main/
    AndroidManifest.xml          包名 com.nightvoyage.worldbook / minSdk 24 / target 35
    java/com/nightvoyage/worldbook/
      MainActivity.java          WebView 壳、系统栏内边距、文件选择器、返回键
      NightNative.java           JS 桥：流式 chat（SSE）与 saveBackup
    res/values/                  奶油白主题、应用名、颜色
    res/mipmap-*/                 新版「夜航」勋章图标（48–192 五档密度 + 圆形 + 自适应前景）
    res/mipmap-anydpi-v26/        自适应图标（背景 #F7F1E4）
    assets/www/
      index.html / app.css / app.js   本地 SPA（与桌面版同一套玩法与文案）
      manual.html                     带图说明书（整页版）
      art/ fonts/ nouveau/            图片与开源字体
  scripts/
    inject_dex.py                 把 classes.dex 追加进 aapt2 产出的 APK
    sign_android_apk.ps1          对齐 / 签名 / 校验（只读已有密钥库）
  build/                          构建中间物（aligned.apk 为未签名成品）
```

## 2. 网页层（assets/www）

- 纯 HTML / CSS / JS，无打包器、无框架。世界书、角色、场景、记忆、时间线都存在
  WebView 的 localStorage（2.0.0 键名 `nightvoyage.android.v2`，读取旧 `nightvoyage.android.v1` 后自动迁移旧场景到独立对话并升到 v2）。
- 页面（8 项导航）：世界大厅 / 世界书 / 角色 / 对话 / 创作 / 新手教程 / 说明书 / 我。2.0.0 移除独立规则、模组、插件大页；规则是世界书里的「规矩」条目，剧本挂在世界书详情右栏，八个插件在场景「设定」与世界书默认值里开关。
- 对话：七步向导（主世界书 → DLC 世界书 → 剧本 → DLC 剧本 → 出场人物 → 叙述视角 → 存档名，留空自动编号如「雾港纪事 001」）；每场对话独立存档，含 locId / tick / 时间 / log / memories / 物品 / 事实 / 剧本进度 / 插件覆盖。
- 剧本：三幕主线、钩子、报酬与四项权限（自定义开局 / 自建人物 / 额外 DLC 剧本 / 切换视角）；支持在当前 DLC 书上再挂 DLC 剧本。
- DLC 世界书：挂在主书下的增量补丁，只追加地点 / 传说 / 规则等，主书优先；可在对话向导中多选。
- 地图：世界页与场景「地图」都是多层向量节点图（地形 / 气候 / 政区 / 路线四层），节点 0–100 归一坐标；按探索与提及点亮，旅行沿路线 `steps` 推进，未走完停在过渡地形并显示「行进中：前往 X（p/t）」。
- 时间：八个插件含 `time`（默认开）与 `voice`（默认关）。从第 1 日 08:00 初秋开始；普通行动 +10 分钟，每次旅行动作 +15 分钟；30 天换季（初秋 / 深冬 / 初春 / 盛夏）。
- 插件：每个世界独立的 8 个开关（物品栏、地图、角色面板、世界输入、时线、动态视觉、时间、人味语感；2.1.0 书页四栏里改在场景「设定」与世界书默认值中开关），关掉后场景对应面板即时隐藏。
- 地图支持：文字地图、图片地图（PNG/JPEG/WebP，≤2 MB，Data URI 存储）、引擎自动地图兜底。
- 手机布局：≤520px 时导航变成 4 列 × 2 行（8 个入口全部直接可见）；场景页单列重排。
- 1.0.4 已有并保留：记忆工作台（改写 / 固定 / 归档）、D20 优势 / 劣势（两次取高 / 取低）、界面偏好（奶油纸 / 高对比、标准 / 大号、完整 / 减弱动效，存于 `ui` 字段并随刷新保留）。
- 2.0.0 新增：单框创作（主世界书 / DLC / 剧本 / 角色，一类一个大文本框，拆成草稿后可逐栏修改再保存；有 Key 走 AI，无 Key 本地规则兜底）、角色库单框拆分（称号 / 身份 / 简介 / 装备 / 口头禅 / 三属性 / 颜色）、世界书详情右栏写剧本与 DLC、单框创建的多层地图与时间状态。
- 数据读写：`localStorage`（键名 `nightvoyage.android.v2`）；在「我」页可导出 JSON 备份，包含世界书、DLC、剧本、角色、对话与设置。

## 3. 原生桥（NightNative）

`window.NightNative` 暴露两个方法：

- `chat(apiKey, baseUrl, model, system, user, id)`
  - 在 daemon 线程用 `HttpURLConnection` POST 到 `<baseUrl>/chat/completions`
    （默认 Base URL `https://api.deepseek.com`，默认模型 `deepseek-chat`）；
  - 请求 `stream: true`，读到 `text/event-stream` 时逐行解析 `data:`，通过
    `window.__nvDelta(id, piece)` 回传增量；
  - 结束或出错回调 `window.__nvDone(id, ok, text)`；错误用 Toast 提示。
- `saveBackup(json, filename)`：Android 10+ 写入「下载/夜航世界书/」，旧系统回落到
  应用外部下载目录；返回保存位置文本。

安全约束：WebView 只加载 `file:///android_asset/www/index.html`，外部 http/https
链接交给系统浏览器，不开启文件访问任意路径；`allowFileAccess` 仅用于本地 assets 资源。

## 4. 构建环境

需要 JDK 17 与 Android SDK（platform 35 + build-tools 35.0.0），不依赖 Gradle 与 Android Studio：

- `JAVA_HOME` → JDK 17
- `ANDROID_SDK_ROOT`（或 `ANDROID_HOME`）→ Android SDK
  - `platforms/android-35/android.jar`
  - `build-tools/35.0.0/`（aapt2 / d8 / zipalign / apksigner / dexdump）

安装 SDK 组件：

```bash
sdkmanager "platforms;android-35" "build-tools;35.0.0"
sdkmanager --licenses
```

## 5. 构建步骤（手工工具链）

在仓库根目录的 PowerShell 中：

```powershell
$root = (Resolve-Path 'android').Path
$main = "$root\app\src\main"
$out  = "$root\build"
$sdk  = if ($env:ANDROID_SDK_ROOT) { $env:ANDROID_SDK_ROOT } else { $env:ANDROID_HOME }
$bt   = "$sdk\build-tools\35.0.0"
$jar  = "$sdk\platforms\android-35\android.jar"
$jdk  = $env:JAVA_HOME
New-Item -ItemType Directory -Force -Path $out | Out-Null
$env:JAVA_HOME = $jdk
$env:Path = "$jdk\bin;$env:Path"

# 1) 资源 + 资源表 + assets
& "$bt\aapt2.exe" compile --dir "$main\res" -o "$out\res.zip"
& "$bt\aapt2.exe" link -o "$out\base.apk" -I $jar `
  --manifest "$main\AndroidManifest.xml" -R "$out\res.zip" -A "$main\assets" `
  --java "$out\gen" --min-sdk-version 24 --target-sdk-version 35 `
  --version-code 11 --version-name 2.4.0 --auto-add-overlay

# 2) 编译 Java（注意：不加 -bootclasspath，否则 lambda 会找不到 LambdaMetafactory）
$files = @("$out\gen\com\nightvoyage\worldbook\R.java",
           "$main\java\com\nightvoyage\worldbook\MainActivity.java",
           "$main\java\com\nightvoyage\worldbook\NightNative.java")
& "$jdk\bin\javac.exe" -source 8 -target 8 -encoding UTF-8 -classpath $jar -d "$out\classes" $files

# 3) d8 生成 classes.dex
& "$bt\d8.bat" --release --lib $jar --min-api 24 --output $out `
  "$out\classes\com\nightvoyage\worldbook\MainActivity.class" `
  "$out\classes\com\nightvoyage\worldbook\NightNative.class" `
  "$out\classes\com\nightvoyage\worldbook\R.class"

# 4) 把 classes.dex 追加进 base.apk（deflate），再对齐
python android\scripts\inject_dex.py
& "$bt\zipalign.exe" -f -p 4 "$out\unaligned.apk" "$out\aligned.apk"
```

> `inject_dex.py` 按脚本自身位置定位 `android/`，从仓库根目录或任意目录运行都可以。
> 版本号在 `AndroidManifest.xml` 的 `android:versionCode` / `android:versionName` 修改；每次发布请递增 versionCode。

## 6. 签名

仓库**不包含密钥库**；签名密钥必须由发布者自己保管。先准备密钥库（已有就跳过）：

```powershell
& "$env:JAVA_HOME\bin\keytool.exe" -genkeypair -v `
  -keystore "<你的密钥库路径>" -alias nightvoyage -keyalg RSA -keysize 2048 -validity 10000
```

然后运行签名脚本（口令为隐藏输入；密钥口令直接回车 = 与密钥库口令相同）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File android\scripts\sign_android_apk.ps1 `
  -Keystore "<你的密钥库路径>" -Alias nightvoyage
```

脚本依次执行 zipalign → apksigner sign → apksigner verify --verbose --print-certs，默认输出
`dist\夜航世界书-Android-<versionName>-signed.apk`。常用参数：`-DryRun` 只检查环境不读密钥、
`-Force` 覆盖已有输出、`-InputApk` / `-OutFile` 换输入输出、`-SdkRoot` / `-JdkHome` 指定工具链
（默认取 `ANDROID_SDK_ROOT` / `JAVA_HOME`；本机未设置且存在 `E:\android-tools\sdk` 与 `E:\android-tools\jdk17` 时会自动回退）。口令经 `KS_PASS` / `KEY_PASS` 环境变量传给 apksigner，结束后清除，不写入磁盘。

一键方式：直接双击项目根目录的 `一键签名安卓.bat`，脚本会提示把密钥库文件拖进窗口（或输入完整路径），再隐藏输入口令。

> 维护者注意：`sign_android_apk.ps1` 含中文，必须保存为 **UTF-8 with BOM**。无 BOM 时 Windows PowerShell 5.1 会在第 72 行附近报解析错误（字符串缺少终止符），一键签名直接失败。改动脚本后先跑 `powershell -NoProfile -ExecutionPolicy Bypass -File android\scripts\sign_android_apk.ps1 -DryRun`，应输出 `[DryRun] 环境检查通过`。

密钥库与口令一旦丢失，已发布应用将无法覆盖升级；也不要把密钥库、口令或 `.jks` 提交进仓库。

## 7. 已验证的状态（维护者构建）

### 2.4.0 · 中文在上 / 英文在下 CTA 与无白闪切换（本机构建，未签名、尚未上传）

- versionCode 11 / versionName 2.4.0；`dist/NightVoyage-Worldbook-Android-2.4.0-unsigned.apk` 11,453,544 字节，SHA-256 `6a8c04613085a238375911b3de3908e364fd8cc5735ee28f12d632acee82fce1`；41 条 zip 条目、testzip None；包内 `app.js` 205,531 B / `app.css` 83,744 B / `index.html` 2,040 B / `manual.html` 6,253,021 B 均与源一致；aapt2 读出 versionCode 11 / versionName 2.4.0。
- CTA 改为中文主标题在上（17px）、英文花体在下（14px），整体更矮（约 52px）；实色暖墨、无渐变。8 处 CTA 的 DOM 顺序也同步换成中文在前，和桌面一致。
- 安卓回归：`and_v21_e2e.mjs` EXIT=0、errors=[]；首页 CTA 实测 order zh=1/en=2、17px/14px、高 52px；书页四栏、骰子、仅 Key 选项、战斗日志全部通过。

### 2.3.0 · 去浏览器回退、紧凑 CTA 与代码收束（本机构建，未签名、尚未上传）

- versionCode 10 / versionName 2.3.0；\`dist/NightVoyage-Worldbook-Android-2.3.0-unsigned.apk\` 11,453,532 字节，SHA-256 \`95ece286ee6a60dfc33f238efae29136125695e18048b6a799ebe8902fb1dc41\`；41 条 zip 条目，testzip 通过；包内 \`app.js\` 205,531 B / \`app.css\` 84,047 B / \`index.html\` 2,040 B / \`manual.html\` 6,253,021 B 均与源一致；aapt2 读出 versionCode 10 / versionName 2.3.0 / minSdk 24。
- 与桌面 2.3.0 对齐：CTA 去掉墨金渐变、改实色暖墨并缩小（英文 24px、中文 13.5px）；去掉整页/气泡/旁白的重播动画与无限循环；保留 v2.1.0 的书页四栏、骰子动画、仅 Key 生成 5 选项、日常/战斗日志。
- Android 回归（scratch/c6354741/and_v21_e2e.mjs）：EXIT=0、errors=[]；八入口、宽屏三栏、手机堆叠、离线无选项、手动命运骰、离线战斗日志、注入假 NightNative 后生成 5 选项并点击进入下一回合均通过。

### 2.2.0 · 顺滑动效与暖墨同步（本机构建，未签名、尚未上传）

- versionCode 9 / versionName 2.2.0；`dist/NightVoyage-Worldbook-Android-2.2.0-unsigned.apk` 11,453,276 字节，SHA-256 `8924009fc3128b345c4c4f5720f47dbaa2e65cb98e66e69bdbbb32632901d1c6`；41 条 zip 条目；包内 `app.js` 202,856 B / `app.css` 83,216 B 与源一致。
- 与桌面 2.2.0 同一轮视觉收束：暖褐墨色、CTA 中英文视觉等大、入场动效只播一次、去掉无限循环渐变与呼吸星、纸张铺开 480ms + 淡出；版面仍是 v2.1.0 的书页四栏与骰子 / 选项 / 战斗日志。

### 2.1.0 · 书页四栏同步（本机构建，未签名、尚未上传）

- versionCode 8 / versionName 2.1.0；`dist/NightVoyage-Worldbook-Android-2.1.0-unsigned.apk` 11,452,772 字节，SHA-256 `32e776ca5fb6a81a0f5282fdc69bec0ff9ad2bc0148823f7414a0e901fbb53bb`；41 条 zip 条目、testzip None；包内 `app.js` 202,923 B / `app.css` 80,774 B / `index.html` 2,040 B / `manual.html` 6,253,021 B 与源一致。
- 场景页改为书页四栏（宽屏三栏 + 现有导航）：角色状态与队伍 / 时间日志（自动日常 / 战斗）、对话框 / 输入栏、地图 / 选项投骰区；手机窄屏按「对话 → 角色状态与日志 → 地图 / 选项投骰区」堆叠。旧记忆 / 时线 / 物品 / 剧本 / 设定收进顶部附录栏。
- 每轮检定自动播放骰子滚动动画并保留最近结果；免费「投一次 d20 · 命运骰」不改判定；**只有存在 API Key（window.NightNative 在线）时**才由模型生成 5 个行动选项（离线只显示提示）。
- 无头 Edge E2E（430×932 与 1280×900，`scratch/c6354741/and_v21_e2e.mjs`）：离线无选项、手动骰 rolling true 值 20、输入「我拔剑砍向守卫」后日志切为战斗、注入假 bridge + 假 Key 后生成 5 选项并可点击推进 tick；errors=[]。
- 一键签名仍需维护者在本机运行 `一键签名安卓.bat` 并输入密钥库口令（2.0.0 的未签名包已在 Release 作为历史资产）。

### 1.0.4 · Android 完整版（已签名发布）

- 包名 `com.nightvoyage.worldbook`，versionCode 5 / versionName 1.0.4，minSdk 24，targetSdk 35，应用名「夜航·世界书」，入口 `com.nightvoyage.worldbook.MainActivity`，权限仅 `android.permission.INTERNET`。
- 1.0.4 新增：记忆工作台（改写 / 固定 / 归档；固定记忆不再随时间衰减，也不会被权重与分数门槛滤掉；归档记忆默认不参与检索，可随时恢复；改写只动正文，不改事件流水）；D20 优势 / 劣势（优势 / 有利 / 占优 / 把握很大 → 掷两次取高，劣势 / 不利 / 被压制 / 处于下风 → 掷两次取低，骰子卡与时间线显示两次骰面）；界面偏好（奶油纸 / 高对比、标准 / 大号、完整 / 减弱动效，存于 localStorage 的 `ui` 字段，高对比会关掉纸纹与玻璃效果）。
- 网页层用无头 Edge（390×844 移动视口）端到端验证通过（2026-12-20）：10 项导航无溢出 → 空书架 → 教程示例发布《雾港纪事》→ 进入旧码头 → 行动「我强行拔剑砍向守卫，有优势」→ 骰子卡「体质检定 · 优势 · d20 12 / 7（取高） + 8 = 20 / 难度 13 · 成功」→ 记忆工作台共 5 条 → 展开改写一条记忆为「我拔剑砍向守卫（改写后的记忆）」→ 固定（记忆列表出现「固定」标签）→ 归档（共 4 条 · 已归档 1 条，active 列表消失）→ 勾选显示已归档（出现「已归档」标签，工作台 5 条）→ 恢复（共 5 条 · 已归档 0 条）→ 关于页显示「Android 完整版 v1.0.4」→ 高对比 / 大号 / 减弱动效三项写入 localStorage 并刷新后保留 → 规则页含优势 / 劣势说明、不再出现「轻装版」；控制台无 error。大号字体实测 body font-size 14.5px → 17px；高对比 body 背景 rgb(255,253,246)、无背景图。
- 签名包：`dist\NightVoyage-Worldbook-Android-1.0.4.apk`（与 `dist\夜航世界书-Android-1.0.4-signed.apk` 同一文件，14,520,803 B，SHA-256 `36f5b92709d19432828993e1e247193b448fadc686233588417c73a1746bf5d1`）；apksigner 校验 v2 / v3 通过（1 signer，RSA 2048，证书 SHA-256 `0fa7b45b4ab9673f0a1d5ade8218a5e47d29fa79e50c33e3604ad839673d3db1`，与 1.0.3 相同，可直接覆盖升级）；58 条 zip 条目，testzip None，包内 `assets/www/app.js` 150,758 B 含 v1.0.4 标记。已上传到 GitHub Release **v1.0.7**。未签名包：`dist\NightVoyage-Worldbook-Android-1.0.4-unsigned.apk`（14,508,350 B，55 条 zip 条目）保留为中间产物。
- 签名工具修复：1.0.4 更新版本号时曾丢失 `sign_android_apk.ps1` 的 UTF-8 BOM，Windows PowerShell 5.1 解析中文失败；已恢复 BOM，并改为一键脚本先提示拖入/输入密钥库路径（提交 `58c4ff1`）。
- 截图：`docs/world/ui-check/46-v104-android-dice.png`、`47-v104-android-memory.png`、`48-v104-android-interface.png`。

### 1.0.3 · Android 完整版（已签名发布）

- 1.0.3 新增完整版：模组页（三幕主线、钩子、报酬、以模组开局）、插件页（7 个每世界独立开关）、创作模组页、场景「模组 / 物品 / 设定」标签、模组丝带与上一幕/下一幕/放下模组、插件开关落地（地图/时线/角色面板/物品栏/世界输入/动态视觉/人味语感）。
- 1.0.3 签名包已发布到 GitHub Release **v1.0.5**，并在 **v1.0.7** 作为 Android 完整版资产再次附带：资产 `NightVoyage-Worldbook-Android-1.0.3.apk`（14,516,707 B，SHA-256 `fbeb3c8be3df18317dc40e2643b414e70a35d03532b6ff4a4cf53f066159aba2`）；apksigner 校验 v2 / v3 通过，证书 SHA-256 与 1.0.2 相同（`0fa7b45b4ab9673f0a1d5ade8218a5e47d29fa79e50c33e3604ad839673d3db1`），可直接覆盖升级。未签名包 `dist\NightVoyage-Worldbook-Android-1.0.3-unsigned.apk`（14,504,698 B）保留为中间产物。
- 1.0.3 的历史 E2E：10 项导航无溢出 → 空书架 → 教程示例建《雾港纪事》→ 发布 → 模组页 → 示例建「雾港的第七盏灯」→ 以模组开局 → 物品「生锈的钥匙」→ 设定「灯塔只在退潮时亮」→ 推进到第 2 / 3 幕 → 插件页关地图与时线 → D20 自动检定卡片 → 记忆 8 条 → 恢复地图与时间线 → 关于页「Android 完整版 v1.0.3」；手机端场景 6 个标签在 390 宽下收紧间距后一屏放下，控制台无错误。
- 历史：1.0.2 签名包（versionCode 3，APK SHA-256 `c792abed0b166107e8532863b01ee0988f5cd86e4548ca1e994a7dc0b5090c0e`）曾由用户在 vivo X Fold3 Pro（OriginOS 7 Fold）真机确认可启动进入大厅；在线流式对话、文件选择与 MediaStore 备份仍建议在真机上逐项验证。
- 启动画面（`art/launch.jpg` / `art/launch-land.jpg`）与应用图标 `art/icon.png` 已随 assets 打包。

## 8. 在线体验 / 网站

仓库根目录的 `.github/workflows/pages.yml` 会在推送到 main / master 时把
`android/app/src/main/assets/www` 作为静态站点部署到 GitHub Pages：
仓库 Settings → Pages → Build and deployment 选择 **GitHub Actions** 即可。
站点地址为 `https://<用户名>.github.io/nightvoyage/`。SPA 使用 hash 路由，直接访问首页即可。

本地预览：

```bash
cd android/app/src/main/assets/www
python -m http.server 8620
# 打开 http://127.0.0.1:8620/
```
