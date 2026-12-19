# 夜航 · 开源发布片

[![夜航开源发布片封面](media/launch-poster.jpg)](media/nightvoyage-open-source-1080p.mp4)

**成片：** [夜航-开源发布片-1080p.mp4](media/nightvoyage-open-source-1080p.mp4) · 86 秒 · 1920×1080 · 30fps · H.264 + AAC

这不是把界面录一遍，而是用一支 86 秒的短片回答三个问题：**AI 为什么需要会记事的海马体、夜航把这套记忆做成了什么、以及它现在已经全部开源。**

## 片子里有什么

| 时间 | 章节 | 画面在讲什么 |
| --- | --- | --- |
| 0:00 | 夜航 · Nightvoyage | 深墨星轨里的品牌开场 |
| 0:06 | 记忆之痛 | 第 7 回合，它已经忘了第 3 回合救过谁 |
| 0:15 | 会记事的海马体 | 相对坐标空间树 / 单边双权重 / 只追加事件流水 / 按主体剪枝检索 |
| 0:25 | 实测 | 真实一局省 47%；十万条事件压测省 93%；全量 6,370 tokens → 检索 190–440 tokens |
| 0:35 | 可以走进去的世界书 | 六栏设定 + 可选地图 + 核心 D20；Windows 独立窗口与 Android 手机同框 |
| 0:47 | DSH 插件 | 六个工具：status / remember / recall / relate / inspect / forget；零 npm 依赖 |
| 0:58 | 全部开源 | 引擎、插件、桌面端、安卓端、网站；MIT 代码 + CC BY 4.0 文档与图片 |
| 1:11 | 夜航，开源了 | 投稿片尾与 GitHub 仓库标识 |

## 规格与制作

- 画面：8 幕，1920×1080 @ 30fps，共 2,580 帧；Python + Pillow 逐帧绘制。
- 配乐：原创程序化生成（numpy 合成，无第三方曲库、无版权争议）。
- 配音：Microsoft Edge TTS `zh-CN-YunyangNeural`；与配乐做过自动躲避混音与响度归一化（成片约 -17.6 LUFS，真峰值 -1.4 dBFS）。
- 字幕：附带 [launch-subtitles.srt](media/launch-subtitles.srt)，可在 B 站 / 播放器作为外挂字幕上传。
- 字体：Noto Serif SC、Cinzel、Cormorant Garamond、Pinyon Script、IM Fell English，许可见 [licenses/fonts](../licenses/fonts)。
- 插画与品牌素材来源见 [docs/WORLD-ART-CREDITS.md](WORLD-ART-CREDITS.md)；全片与源码采用同一套开源许可：代码 MIT，文档与图片 CC BY 4.0。
- 成片 SHA-256：`81D19CECC1A5AEC85A4FFBA706296A78638C45C0F10CE176165F0B806F7E93AF`

## B 站投稿文案（可直接复制）

**标题**

```text
【开源】我给 AI 装了一个会记事的海马体，整套引擎开源了｜夜航 Nightvoyage
```

**简介**

```text
AI 聊得越久，忘得越快？
我们给 AI 做了一个会记事的海马体：相对坐标空间树、单边双权重、只追加的事件流水、按主体剪枝的记忆检索。

真实一局，上下文省 47%；十万条事件压测，上下文省 93%。
它也是一本可以走进去的世界书：六栏设定、可选地图、核心 D20，还有会记住你的 NPC。

现在整套东西全部开源：
- 空间记忆引擎（Python）
- DSH 插件（6 个工具，零 npm 依赖）
- Windows 独立窗口桌面端
- Android 应用
- 世界书网站（GitHub Pages）

代码 MIT，文档与插画 CC BY 4.0。
GitHub：https://github.com/aA111111aa28/nightvoyage

BGM 为原创程序化配乐；配音为 AI TTS；插画为 CC BY 4.0 开源素材。
```

**标签**

```text
开源, AI, 人工智能, 独立开发, 记忆, DSH, DeepSeek, 世界书, 跑团, Python, 桌面应用, 安卓
```

**封面**：`media/launch-poster.jpg`；**字幕**：`media/launch-subtitles.srt`；**分区**：科技 → 计算机技术。

## 文件

- [nightvoyage-open-source-1080p.mp4](media/nightvoyage-open-source-1080p.mp4) — 成片
- [launch-poster.jpg](media/launch-poster.jpg) — 16:9 封面
- [launch-subtitles.srt](media/launch-subtitles.srt) — 中文字幕
