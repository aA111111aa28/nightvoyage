# 素材与字体来源 / Credits

本页记录「夜航 · 世界书」浅色改版（奶油白 + 薄荷绿 + 珊瑚橙 / 新艺术与维多利亚装帧）所用装饰图与字体的来源、许可与落盘位置。所有装饰图均为公有领域作品；所有字体均为 SIL Open Font License 1.1（OFL）。

## 一、新艺术 / 工艺美术运动装饰图（公有领域）

图片文件在 `static/world/nouveau/`，下载尺寸宽 1800 px。来源为 Wikimedia Commons，原始文件可通过 `https://commons.wikimedia.org/wiki/Special:FilePath/<文件名>?width=1800` 获取。

| 本地文件 | 作品 | 作者 / 年代 | Commons 原始文件名 | 许可 |
| --- | --- | --- | --- | --- |
| `mucha28.jpg` | 《Documents décoratifs》图版 28 | Alphonse Mucha，1901 | `28_mucha_documentsdecoratifs_1901.jpg` | 公有领域 |
| `mucha33.jpg` | 《Documents décoratifs》图版 33 | Alphonse Mucha，1901 | `33_mucha_documentsdecoratifs_1901.jpg` | 公有领域 |
| `mucha36.jpg` | 《Documents décoratifs》图版 36 | Alphonse Mucha，1901 | `36_mucha_documentsdecoratifs_1901.jpg` | 公有领域 |
| `mucha38.jpg` | 《Documents décoratifs》图版 38 | Alphonse Mucha，1901 | `38_mucha_documentsdecoratifs_1901.jpg` | 公有领域 |
| `mucha40.jpg` | 《Documents décoratifs》图版 40 | Alphonse Mucha，1901 | `40_mucha_documentsdecoratifs_1901.jpg` | 公有领域 |
| `mucha60.jpg` | 《Documents décoratifs》图版 60 | Alphonse Mucha，1901 | `60_mucha_documentsdecoratifs_1901.jpg` | 公有领域 |
| `morris-daisy.jpg` | 「Daisy」壁纸（1864） | William Morris，1864 | `Morris_Daisy_wallpaper_1864.jpg` | 公有领域 |
| `talwin-endpaper.jpg` | 环衬图案（约 1905） | Talwin Morris，约 1905 | `Endpaper_-_circa_1905_-_Talwin_Morris.jpg` | 公有领域 |

说明：Alphonse Mucha 逝世于 1939 年，William Morris 逝世于 1896 年，Talwin Morris 逝世于 1911 年；以上作品早已进入公有领域，可自由复制、改编与商用。项目内对图片做了裁切、透明叠加与低对比度纸纹化处理。

## 二、字体（SIL Open Font License 1.1）

字体文件在 `static/world/fonts/`，来自 fontsource 的预构建 woff2（经 jsDelivr 分发）。OFL 允许免费使用、嵌入与再分发，不得单独出售字体文件本身。

| 本地文件 | 字体 | 设计者 | fontsource 包 |
| --- | --- | --- | --- |
| `noto-serif-sc-400.woff2` / `600` / `700` | Noto Serif SC | Google / Adobe | `@fontsource/noto-serif-sc` |
| `cinzel-400.woff2` / `600` / `700` | Cinzel | Natanael Gama | `@fontsource/cinzel` |
| `cormorant-garamond-400.woff2` / `500` / `600`，及 `400i` / `500i` | Cormorant Garamond | Christian Thalmann | `@fontsource/cormorant-garamond` |
| `pinyon-script-400.woff2` | Pinyon Script | Nicole Fally | `@fontsource/pinyon-script` |
| `im-fell-english-400.woff2` / `400i` | IM Fell English | Igino Marini | `@fontsource/im-fell-english` |

用法：中文标题与正文衬线用 Noto Serif SC；英文大写标题用 Cinzel（小型大写 / 字距拉开）；拉丁正文与引句用 Cormorant Garamond 及其斜体；花体副题用 Pinyon Script；古书印刷感正文用 IM Fell English。样式入口为 `static/world/theme.css`。

## 三、场景插画

`docs/world/art/ui/` 与 `docs/world/art/cover/` 中的场景插画由本地 ComfyUI + DreamShaper 8 生成，模型权重不随本项目分发；其余界面装饰仅使用上表公有领域素材与 CSS 自绘曲线，不引入第三方付费图库。品牌封面、启动页与「夜航」勋章（`static/world/` 下的 cover / splash / emblem / icon / app.ico）为本项目原创，按 CC BY 4.0 发布（见根目录 `LICENSE-DOCS` 与 `NOTICE`）。生成插画仅作示意内容，商用前请自行核对模型许可。

最后更新：2026-12-19
