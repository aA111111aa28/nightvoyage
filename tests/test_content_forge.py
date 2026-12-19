"""内容工坊：导入、拆分、规范化与 AI 回退。"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import content_forge as cf  # noqa: E402

SAMPLE = """世界名：雾港纪事
【背景】
一座被潮汐与雾包围的自由港，船东与守夜人轮流坐庄。
规则：低魔，施法要拿记忆作抵押。
角色：赛拉
身份：守夜人
一句话：雾里的事，问我不如问灯。
体质：8 理智：7 声望：4
装备：旧灯，短刀
规则书：雾港规则
标签：轻量
- d20 + 属性 ≥ 难度即成功
- 失败扣 1 点对应属性
【地点】
旧码头|木桩上挂着一排生锈的灯|昨晚有人从水里爬上来
灯塔广场：雾里只有一盏灯亮着
【传说】
三百年前，灯塔第一次没有亮。
【模组】
标题：雾港的第七盏灯
梗概：灯油只剩最后一夜，三方都在等它熄灭。
第一幕：旧码头|守夜人拦路
第二幕：灯塔|雾里有人先开了枪
钩子：守夜人请你查一桩不该发生的失踪
报酬：一盏不灭的灯
【地图】
旧码头在北，灯塔广场在东。
"""


class _FakeConnector:
    available = True

    def __init__(self, reply):
        self.reply = reply
        self.calls = 0

    def chat(self, messages, **kwargs):
        self.calls += 1
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def test_parse_local_splits_worldbook_characters_ruleset_module():
    result = cf.parse_local(SAMPLE, "雾港.md")
    wb = result["worldbook"]
    assert wb["name"] == "雾港纪事"
    assert "自由港" in wb["background"]
    assert any("低魔" in line for line in wb["rules"])
    assert [x["name"] for x in wb["locations"]] == ["旧码头", "灯塔广场"]
    assert wb["locations"][0]["hook"] == "昨晚有人从水里爬上来"
    assert wb["legends"] == ["三百年前，灯塔第一次没有亮。"]
    assert wb["map"]["mode"] == "text" and "旧码头在北" in wb["map"]["text"]

    assert len(result["characters"]) == 1
    char = result["characters"][0]
    assert char["name"] == "赛拉" and char["role"] == "守夜人"
    assert char["stats"] == {"体质": 8, "理智": 7, "声望": 4}
    assert char["gear"] == ["旧灯", "短刀"]

    ruleset = result["ruleset"]
    assert ruleset["name"] == "雾港规则" and ruleset["tag"] == "轻量"
    assert len(ruleset["bullets"]) == 2

    module = result["module"]
    assert module["title"] == "雾港的第七盏灯"
    assert "灯油" in module["pitch"]
    assert module["scenes"] == ["旧码头：守夜人拦路", "灯塔：雾里有人先开了枪"]
    assert module["hooks"] == ["守夜人请你查一桩不该发生的失踪"]
    assert module["reward"] == "一盏不灭的灯"


def test_parse_local_plain_prose_becomes_worldbook():
    result = cf.parse_local("灰烬之城\n灰烬之城建在火山口上，城里的人靠烧记忆取暖。", "设定.txt")
    wb = result["worldbook"]
    assert wb["name"] == "灰烬之城"
    assert "火山口" in wb["background"]
    assert result["characters"] == []
    assert result["ruleset"] is None and result["module"] is None


def test_parse_source_accepts_json_bundle():
    payload = {
        "worldbook": {"name": "潮汐之书", "background": "一座会随潮水移动的城。", "rules": ["潮汐即魔法"], "locations": [], "legends": [], "map": {}},
        "characters": [{"name": "潮生", "role": "引路人", "line": "跟着灯走。", "stats": {"体质": 50, "理智": -3, "声望": 4}, "gear": ["灯"]}],
        "ruleset": {"name": "潮汐规则", "tag": "轻量", "desc": "一条难度线", "bullets": ["d20 + 属性 ≥ 难度"]},
        "module": {"title": "潮汐之下", "pitch": "城要沉了", "scenes": ["码头：找船"]},
    }
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    out = cf.parse_source("bundle.json", raw)
    assert out["source"]["filename"] == "bundle.json"
    assert out["source"]["engine"] == "import"
    bundle = out["bundle"]
    assert bundle["worldbook"]["name"] == "潮汐之书"
    assert bundle["characters"][0]["stats"] == {"体质": 10, "理智": 1, "声望": 4}
    assert bundle["ruleset"]["name"] == "潮汐规则"
    assert bundle["module"]["title"] == "潮汐之下"


def test_extract_text_handles_markdown_and_rejects_bad_inputs():
    text = cf.extract_text("readme.md", "# 标题\n\n正文".encode("utf-8"))
    assert "正文" in text
    with pytest.raises(cf.ForgeError):
        cf.extract_text("map.png", b"x")
    with pytest.raises(cf.ForgeError):
        cf.extract_text("empty.txt", b"")
    with pytest.raises(cf.ForgeError):
        cf.extract_text("blank.txt", b"   \n")
    with pytest.raises(cf.ForgeError):
        cf.extract_text("broken.pdf", b"not a pdf")
    with pytest.raises(cf.ForgeError):
        cf.extract_text("big.txt", b"x" * (cf.MAX_FILE_BYTES + 1))


def test_extract_text_reads_pdf():
    fitz = pytest.importorskip("fitz")
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "HELLO PDF WORLD")
    raw = doc.tobytes()
    doc.close()
    text = cf.extract_text("sample.pdf", raw)
    assert "HELLO PDF" in text


def test_normalizers_clamp_and_default():
    assert cf.normalize_character({"name": ""}) is None
    char = cf.normalize_character({"name": "甲", "stats": {"体质": "12", "理智": "x", "声望": 0}, "gear": "刀，灯"})
    assert char["stats"] == {"体质": 10, "理智": 6, "声望": 1}
    assert char["gear"] == ["刀", "灯"]
    assert cf.normalize_ruleset({"name": "只有名字", "bullets": []}) is None
    ruleset = cf.normalize_ruleset({"name": "轻规则", "bullets": ["一", "一", "二"], "tag": "1234567890"})
    assert ruleset["bullets"] == ["一", "二"] and len(ruleset["tag"]) == 8
    assert cf.normalize_module({"title": "空模组"}) is None
    module = cf.normalize_module({"title": "短模组", "scenes": [["码头", "有人等你"]]})
    assert module["scenes"] == ["码头：有人等你"]
    assert module["reward"] == "一段没人记得的往事。"
    assert module["players"] == "1–4 人"


def test_ai_forge_without_key_uses_local_parser():
    out = cf.ai_forge(SAMPLE, None, "雾港.md")
    assert out["engine"] == "local"
    assert out["bundle"]["worldbook"]["name"] == "雾港纪事"
    off = cf.ai_forge(SAMPLE, cf.OfflineConnector())
    assert off["engine"] == "local"


def test_ai_forge_uses_ai_reply_and_merges_missing_parts():
    reply = "```json\n" + json.dumps({
        "worldbook": {"name": "AI 雾港", "background": "AI 写的背景。", "rules": ["规则一"], "locations": [], "legends": [], "map": {}},
        "characters": [{"name": "AI 角色", "role": "线人", "stats": {"体质": 5, "理智": 9, "声望": 3}}],
        "ruleset": None,
        "module": {"title": "AI 模组", "pitch": "AI 梗概", "scenes": ["码头：等人"]},
    }, ensure_ascii=False) + "\n```"
    fake = _FakeConnector(reply)
    out = cf.ai_forge(SAMPLE, fake)
    assert fake.calls == 1
    assert out["engine"] == "ai"
    bundle = out["bundle"]
    assert bundle["worldbook"]["name"] == "AI 雾港"
    assert bundle["characters"][0]["name"] == "AI 角色"
    # AI 没给的规则书回落到本地解析结果。
    assert bundle["ruleset"]["name"] == "雾港规则"
    assert bundle["module"]["title"] == "AI 模组"


def test_ai_forge_falls_back_when_connector_fails():
    fake = _FakeConnector(RuntimeError("网络断了"))
    out = cf.ai_forge(SAMPLE, fake)
    assert out["engine"] == "local"
    assert out["bundle"]["worldbook"]["name"] == "雾港纪事"
    bad = cf.ai_forge(SAMPLE, _FakeConnector("不是 JSON"))
    assert bad["engine"] == "local"


def test_ai_assist_offline_templates():
    for kind, probe in (("worldbook", "name"), ("character", "stats"), ("ruleset", "bullets"), ("module", "scenes")):
        out = cf.ai_assist(kind, "雾港", None)
        assert out["engine"] == "local" and probe in out["data"]
    with pytest.raises(cf.ForgeError):
        cf.ai_assist("nope", "x", None)


def test_ai_assist_online_and_fallback():
    reply = json.dumps({"name": "提灯人", "role": "引路人", "line": "灯在，路就在。",
                        "stats": {"体质": 5, "理智": 8, "声望": 6}, "gear": ["提灯", "旧地图"]}, ensure_ascii=False)
    fake = _FakeConnector(reply)
    out = cf.ai_assist("character", "一个提灯的引路人", fake)
    assert out["engine"] == "ai"
    assert out["data"]["name"] == "提灯人" and out["data"]["gear"] == ["提灯", "旧地图"]

    failed = cf.ai_assist("module", "雾港", _FakeConnector(RuntimeError("限流")))
    assert failed["engine"] == "local" and failed["data"]["scenes"]
    broken = cf.ai_assist("ruleset", "x", _FakeConnector("{}"))
    assert broken["engine"] == "local" and broken["data"]["bullets"]
