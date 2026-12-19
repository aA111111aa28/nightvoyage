"""人味语感 · 旁白后处理

模型写出来的毛病，多半不是「不够华丽」，而是：翻译腔、套话、总结句、
把动作解释成情绪、每段都收得很整齐。这里只做减法与少量替换。

不改事实、不改人物关系、不增加情节；对白仍然保持「名字：台词」的行格式。
"""
from __future__ import annotations

import re

# 出现这些词，整句删掉。它们几乎只在模型腔里出现。
_CLICHE_SENT = [
    r"空气(?:仿佛|似乎|好像|都)?(?:凝|安静|静)了?(?:下来)?",
    r"命运的齿轮", r"这一刻", r"心中一凛", r"心头一紧",
    r"眼神(?:变得)?复杂", r"嘴角(?:微微)?(?:勾起|上扬)", r"意味深长",
    r"不易察觉", r"难以言喻", r"说不出的", r"仿佛在诉说", r"像在诉说",
    r"这一切", r"某种(?:说不清|难以言说)", r"仿佛时间", r"时间(?:仿佛|似乎)静止",
    r"如同.*?一般", r"像是.*?的化身", r"无声地诉说",
]
_CLICHE_RE = re.compile("|".join(_CLICHE_SENT))

# 词级替换：从模型腔换成日常说法。
_WORD_MAP = [
    ("仿佛", "像是"), ("似乎", "像是"), ("好似", "像是"),
    ("不由得", ""), ("不由自主地", ""), ("下意识地", ""),
    ("微微", ""), ("缓缓", ""), ("轻轻地", ""), ("轻声", "低声"),
    ("一丝", "一点"), ("一抹", "一点"), ("一缕", "一点"),
    ("瞳孔骤缩", "眼睛一缩"), ("深吸一口气", "吸了口气"),
    ("沉默了片刻", "没立刻接话"), ("沉默片刻", "没立刻接话"),
    ("缓缓开口", "开口"), ("一字一句地", "一字一句"),
    ("露出一丝笑意", "笑了一下"), ("露出一抹笑意", "笑了一下"),
    ("眼中闪过一丝", "眼里有一点"), ("眼中闪过一抹", "眼里有一点"),
]

# 空的总结句 / 提示句，整行删。
_META_LINE = re.compile(
    r"^[（(]?\s*(?:未完待续|待续|你想怎么做|你打算怎么做|接下来你(?:要|会)?|"
    r"请告诉我你的行动|你的选择是什么)[^）)]*[）)]?$"
)
_SPEECH_SAY = re.compile(
    r"^([^：:\s]{1,10})(?:说道|说|问道|答道|低声道|笑道|喊道)[：:]\s*[“\"「](.+?)[”\"」]$"
)
_SPEECH_QUOTE = re.compile(
    r"^([^：:\s]{1,10})[：:]\s*[“\"「](.+?)[”\"」]$"
)


def _clean_line(line: str) -> str:
    line = line.rstrip()
    if not line.strip():
        return ""
    if _META_LINE.match(line.strip()):
        return ""
    # 对白：只清台词内部，保留「名字：」前缀。
    say = _SPEECH_SAY.match(line.strip())
    if say:
        line = say.group(1) + "：" + say.group(2)
    m = re.match(r"^([^：:\s]{1,10})[：:]\s*(.+)$", line)
    prefix, body = (m.group(1) + "：", m.group(2)) if m else ("", line)
    body = _SPEECH_QUOTE.sub(r"\1：\2", body)
    # 旁白才整句删套话；对白里删整句会丢人物的话，只做词级替换。
    if not prefix:
        pieces = re.split(r"(?<=[。！？!?])", body)
        kept = [p for p in pieces if p and not _CLICHE_RE.search(p)]
        body = "".join(kept).strip()
    for old, new in _WORD_MAP:
        body = body.replace(old, new)
    body = re.sub(r"[，,]{2,}", "，", body)
    body = re.sub(r"[。！？!?]{2,}", lambda m: m.group(0)[0], body)
    body = re.sub(r"\s+", " ", body).strip()
    return (prefix + body) if prefix else body


def local_clean(text: str) -> str:
    """不调用模型的减法。保留段落与「名字：台词」格式。"""
    if not text:
        return ""
    out: list[str] = []
    seen: list[str] = []
    for raw in str(text).replace("\r\n", "\n").split("\n"):
        line = _clean_line(raw)
        if not line:
            if out and out[-1] != "":
                out.append("")
            continue
        if line in seen[-3:]:
            continue
        seen.append(line)
        out.append(line)
    # 去掉尾部空行
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out)


_SPEAKER_RE = re.compile(r"^([^：:\s]{1,10})[：:]", re.M)
_NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def _facts(text: str) -> tuple[set[str], set[str]]:
    """台词说话人与阿拉伯数字：二审不能把它们改没。"""
    return set(_SPEAKER_RE.findall(text)), set(_NUM_RE.findall(text))

def _ratio_ok(before: str, after: str) -> bool:
    if not after:
        return False
    n, m = len(before), len(after)
    return 0.68 <= m / max(1, n) <= 1.45


def humanize(text: str, connector=None, *, world: str = "", player_text: str = "",
             known: tuple = (), second_pass: bool = True) -> str:
    """先做本地减法；插件开着且有模型时，再让模型只修文风。

    第二遍只在原文有明显模型腔或长度足够时触发，省一半延迟与 token。
    """
    local = local_clean(text)
    if not second_pass or connector is None or not getattr(connector, "available", False):
        return local
    if len(local) < 120 and not _CLICHE_RE.search(str(text)):
        return local
    sys = (
        "你是一名中文小说编辑，只做文风修订，不改事实、不改人物关系、不增加情节。"
        "把下面这段跑团旁白改得更像人写的：去掉翻译腔、套话、排比、总结句和情绪解释；"
        "保留所有专有名词、数字、物件与「名字：台词」的行格式；不要写成散文诗；"
        "长度与原文接近；只输出修订后的正文，不要说明你改了什么。"
    )
    user = (("世界：" + world + "\n") if world else "") + \
           ("玩家刚说：" + player_text + "\n\n") + "原文：\n" + local
    try:
        revised = connector.chat([
            {"role": "system", "content": sys},
            {"role": "user", "content": user},
        ], temperature=0.55, max_tokens=800).strip()
        revised = local_clean(revised)
        before_spk, before_num = _facts(local)
        after_spk, after_num = _facts(revised)
        if (before_spk <= after_spk and before_num <= after_num
                and _ratio_ok(local, revised)):
            return revised
    except Exception:  # noqa: BLE001 - 二审失败就用一审结果
        pass
    return local


def looks_machine(text: str) -> bool:
    """给测试与插件页用：这段文字里还有没有明显的模型腔。"""
    return bool(_CLICHE_RE.search(text or ""))
