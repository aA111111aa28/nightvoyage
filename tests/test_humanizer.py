"""人味语感插件与 UI 省字回归。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import humanizer  # noqa: E402
import world_core as wc  # noqa: E402


def test_local_clean_removes_cliche_but_keeps_dialogue() -> None:
    raw = ("灰从门缝里渗进来，落在你靴面上。你的心中不由得一凛，仿佛这一刻空气都凝固了。\n"
           "赛拉说道：“这一刻我等了很久，仿佛你昨天才走。”")
    out = humanizer.local_clean(raw)
    assert "空气都凝固" not in out and "心中不由得" not in out
    assert out.splitlines()[0].startswith("灰从门缝里渗进来")
    assert out.splitlines()[1].startswith("赛拉：")
    assert "这一刻我等了很久" in out, "对白里的句子不能因为套话词被整句删掉"


def test_voice_plugin_is_registered_and_toggleable(tmp_path: Path) -> None:
    assert "voice" in wc.PLUGIN_INDEX
    eng = wc.WorldEngine("ashen", data_dir=tmp_path)
    assert {p["id"]: p["enabled"] for p in eng.plugins()}["voice"] is True
    eng.toggle_plugin("voice", False)
    again = wc.WorldEngine("ashen", data_dir=tmp_path)
    assert {p["id"]: p["enabled"] for p in again.plugins()}["voice"] is False


def test_missing_character_is_fixed() -> None:
    ashen = wc.WORLD_INDEX["ashen"]
    assert any("一道诅咒" in r for r in ashen["worldbook"]["rumors"])
    assert not any("一道咒。" in r for r in ashen["worldbook"]["rumors"])


def test_ui_has_no_visible_truncation() -> None:
    src = (ROOT / "app_world.py").read_text(encoding="utf-8")
    for bad in ("[:44]", "[:52]", "[:160]", "[:10] +"):
        assert bad not in src, "UI 里还有省字截断：" + bad


class _FakeConnector:
    available = True

    def __init__(self, reply: str) -> None:
        self.reply = reply

    def chat(self, messages, **kwargs) -> str:  # noqa: ANN001
        return self.reply


_ORIGINAL = (
    "灰从门缝里渗进来，落在你靴面上，带着一股冷意。远处的钟楼敲了三下，"
    "声音穿过湿透的街巷，压得人说话都低了一分。街角有人在收摊，"
    "木板一块块叠起来，没人抬头看你。\n"
    "赛拉：那笔钱有五十万枚，分十七趟运进城，你别声张。\n"
    "你看见他手指在桌面上轻轻敲了两下，像是在数什么。"
)
_REVISED = (
    "灰从门缝里钻进来，落在靴面上。钟楼敲了三下，声音沉进湿街。"
    "街角有人收摊，木板一块块叠起，没人抬头。\n"
    "赛拉：那笔钱有五十万枚，分十七趟运进城，别声张。\n"
    "他指尖在桌面上敲了两下，像在数什么。"
)


def test_second_pass_runs_and_keeps_speakers() -> None:
    out = humanizer.humanize(_ORIGINAL, _FakeConnector(_REVISED))
    assert "钻进来" in out
    assert "赛拉：" in out


def test_second_pass_falls_back_when_speaker_is_lost() -> None:
    bad = _REVISED.replace("赛拉：", "有人说：")
    out = humanizer.humanize(_ORIGINAL, _FakeConnector(bad))
    assert "赛拉：" in out
    assert "钻进来" not in out, "改丢了说话人就必须退回一审"
