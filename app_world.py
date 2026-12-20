"""夜航 · 世界书引擎（Streamlit 前端）

页面：世界大厅 / 世界书 / 角色 / 规则 / 插件 / 创作 / 我；模组挂在每本
世界书下面，不再是顶层大广场。一本世界 = 世界书 + 角色 + 规则 + 可选模组。
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import time
import traceback
import zipfile
from contextlib import contextmanager
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import community as cm
import content_forge as cf
import guide_content as guide
import world_audit as wa
import world_core as wc

ROOT = Path(__file__).parent
APP_VERSION = "1.0.7"
ART = ROOT / "docs" / "world" / "art"
ART_UI = ART / "ui"

st.set_page_config(page_title="夜航 · 世界书", layout="wide",
                   initial_sidebar_state="expanded")

SS = st.session_state
SS.setdefault("page", "hall")
SS.setdefault("w", "")
SS.setdefault("l", "gate")
SS.setdefault("module", "")
SS.setdefault("engines", {})
SS.setdefault("ui_theme", "cream")
SS.setdefault("ui_font", "normal")
SS.setdefault("ui_motion", "full")
SS.setdefault("base_url", "")
SS.setdefault("model", "")
if "profile" not in SS:
    SS.profile = wc.load_profile()

# 本机记住的 Key（%USERPROFILE%\.dnd_memory_engine\settings.json，不入仓库）自动接入
if not SS.get("api_key"):
    try:
        import local_settings as _ls
        SS.api_key = _ls.get_api_key() or ""
    except Exception:  # noqa: BLE001 - 读不到就当没有 Key
        SS.api_key = ""
if not SS.get("base_url") or not SS.get("model"):
    try:
        import local_settings as _ls0
        SS.base_url = SS.get("base_url") or _ls0.get_base_url()
        SS.model = SS.get("model") or _ls0.get_model()
    except Exception:  # noqa: BLE001 - 读不到就用默认接口
        pass
if not SS.get("_ui_loaded"):
    try:
        import local_settings as _ls1
        SS.ui_theme = _ls1.get_ui("ui_theme", SS.get("ui_theme") or "cream")
        SS.ui_font = _ls1.get_ui("ui_font", SS.get("ui_font") or "normal")
        SS.ui_motion = _ls1.get_ui("ui_motion", SS.get("ui_motion") or "full")
    except Exception:  # noqa: BLE001 - 读不到就用默认界面
        pass
    SS._ui_loaded = True

NAV = [("hall", "世界大厅", "厅"), ("worlds", "世界书", "书"), ("chars", "角色", "角"),
       ("rules", "规则", "规"), ("mods", "模组", "模"), ("plugins", "插件", "插"),
       ("create", "创作", "创"), ("tutorial", "新手教程", "学"), ("manual", "说明书", "典"),
       ("me", "我", "我")]

cm.register()

COVER = {}
COVER_DIR = ART / "cover"


def esc(t) -> str:
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


@st.cache_data(show_spinner=False)
def _art_uri(key: str, stamp: float = 0.0) -> str:
    for cand in (ART_UI / (key + ".jpg"), ART / (key + ".jpg"), ART / (key + ".png")):
        if cand.exists():
            try:
                return "data:image/" + ("jpeg" if cand.suffix == ".jpg" else "png") + ";base64," + \
                    base64.b64encode(cand.read_bytes()).decode("ascii")
            except OSError:
                return ""
    return ""


def art_uri(key: str) -> str:
    stamp = 0.0
    for cand in (ART_UI / (key + ".jpg"), ART / (key + ".jpg"), ART / (key + ".png")):
        if cand.exists():
            stamp = cand.stat().st_mtime
            break
    return _art_uri(key, stamp)


@st.cache_data(show_spinner=False)
def _cover_uri(world_id: str, stamp: float = 0.0) -> str:
    for cand in (COVER_DIR / (world_id + ".jpg"), COVER_DIR / (world_id + ".png")):
        if cand.exists():
            try:
                return ("data:image/" + ("jpeg" if cand.suffix == ".jpg" else "png") + ";base64,"
                        + base64.b64encode(cand.read_bytes()).decode("ascii"))
            except OSError:
                return ""
    return ""


def cover_uri(world_id: str) -> str:
    stamp = 0.0
    for cand in (COVER_DIR / (world_id + ".jpg"), COVER_DIR / (world_id + ".png")):
        if cand.exists():
            stamp = cand.stat().st_mtime
            break
    return _cover_uri(world_id, stamp) or art_uri(COVER.get(world_id, ""))


def go(page: str, **kw) -> None:
    SS.page = page
    for k, v in kw.items():
        SS[k] = v
    # 同步地址栏，否则刷新/重跑时 ?page= 会把页面拽回旧值
    try:
        st.query_params["page"] = page
        if "w" in kw:
            st.query_params["w"] = kw["w"]
        if "l" in kw:
            st.query_params["l"] = kw["l"]
    except Exception:  # noqa: BLE001 - 老版本 Streamlit 没有 query_params
        pass
    st.rerun()


def engine(wid: str) -> wc.WorldEngine:
    key = "eng-" + wid
    if key not in SS.engines:
        SS.engines[key] = wc.WorldEngine(wid)
    return SS.engines[key]


def profile() -> dict:
    return SS.profile


def world_meta(wid: str) -> dict:
    return wc.WORLD_INDEX[wid]


def world_label(wid: str) -> str:
    return wc.WORLD_INDEX.get(wid or "", {}).get("name", "通用")


def _location_count(w: dict) -> int:
    """世界书里作者真正写下的地点数（不含空地点时补的占位）。"""
    return len(wc.locations_without_placeholder(w))


NPC_COLORS = ["#8fb7ff", "#e0a3c8", "#9fe0a0", "#e6c07b", "#c8b8ff",
              "#8fd6d0", "#d9a26a", "#b8c98a", "#e59a7a", "#a9b6d9"]


def _rgb(c: str) -> tuple[int, int, int]:
    c = (c or "#b9a98c").lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    except ValueError:
        return 185, 169, 140


def _near(a: str, b: str, gap: int = 52) -> bool:
    ra, ga, ba = _rgb(a)
    rb, gb, bb = _rgb(b)
    return abs(ra - rb) + abs(ga - gb) + abs(ba - bb) < gap


def npc_color(wid: str, name: str) -> str:
    e = engine(wid)
    short = name.split("·")[0]
    base = "#b9a98c"
    used: list[str] = []
    for n in e.npcs():
        if n["name"] == name or n["name"].split("·")[0] == short:
            base = n.get("accent") or base
        else:
            used.append(n.get("accent") or "#b9a98c")
    for c in e.party():
        if c["name"] == name or c["name"].split("·")[0] == short:
            base = c["color"]
        else:
            used.append(c["color"])
    me = profile()["color"]
    # 玩家选了颜色之后，NPC 不能再撞色：先试本色，再按固定顺序找第一个与玩家、
    # 与同场其他 NPC 都拉得开的颜色。名字固定 → 结果稳定，不会每帧变色。
    for cand in [base] + NPC_COLORS:
        if _near(cand, me, 70):
            continue
        if any(_near(cand, u, 46) for u in used if u):
            continue
        return cand
    return base


def party_names(wid: str) -> set:
    names = {profile()["name"], "你"}
    for c in engine(wid).party():
        names.add(c["name"])
    return names


def known_speakers(wid: str) -> set:
    out = {n["name"] for n in engine(wid).npcs()}
    out |= {c["name"] for c in engine(wid).party()}
    out |= party_names(wid)
    return out


CSS = """<style>

/* ===== Nightvoyage · Victorian Atelier theme ===== */
@font-face{font-family:"Noto Serif SC";src:url("/app/static/world/fonts/noto-serif-sc-400.woff2") format("woff2");font-weight:400;font-style:normal;font-display:swap}
@font-face{font-family:"Noto Serif SC";src:url("/app/static/world/fonts/noto-serif-sc-600.woff2") format("woff2");font-weight:600;font-style:normal;font-display:swap}
@font-face{font-family:"Noto Serif SC";src:url("/app/static/world/fonts/noto-serif-sc-700.woff2") format("woff2");font-weight:700;font-style:normal;font-display:swap}
@font-face{font-family:"Cinzel";src:url("/app/static/world/fonts/cinzel-400.woff2") format("woff2");font-weight:400;font-style:normal;font-display:swap}
@font-face{font-family:"Cinzel";src:url("/app/static/world/fonts/cinzel-600.woff2") format("woff2");font-weight:600;font-style:normal;font-display:swap}
@font-face{font-family:"Cinzel";src:url("/app/static/world/fonts/cinzel-700.woff2") format("woff2");font-weight:700;font-style:normal;font-display:swap}
@font-face{font-family:"Cormorant Garamond";src:url("/app/static/world/fonts/cormorant-garamond-400.woff2") format("woff2");font-weight:400;font-style:normal;font-display:swap}
@font-face{font-family:"Cormorant Garamond";src:url("/app/static/world/fonts/cormorant-garamond-500.woff2") format("woff2");font-weight:500;font-style:normal;font-display:swap}
@font-face{font-family:"Cormorant Garamond";src:url("/app/static/world/fonts/cormorant-garamond-600.woff2") format("woff2");font-weight:600;font-style:normal;font-display:swap}
@font-face{font-family:"Cormorant Garamond";src:url("/app/static/world/fonts/cormorant-garamond-400i.woff2") format("woff2");font-weight:400;font-style:italic;font-display:swap}
@font-face{font-family:"Cormorant Garamond";src:url("/app/static/world/fonts/cormorant-garamond-500i.woff2") format("woff2");font-weight:500;font-style:italic;font-display:swap}
@font-face{font-family:"Pinyon Script";src:url("/app/static/world/fonts/pinyon-script-400.woff2") format("woff2");font-weight:400;font-style:normal;font-display:swap}
@font-face{font-family:"IM Fell English";src:url("/app/static/world/fonts/im-fell-english-400.woff2") format("woff2");font-weight:400;font-style:normal;font-display:swap}
@font-face{font-family:"IM Fell English";src:url("/app/static/world/fonts/im-fell-english-400i.woff2") format("woff2");font-weight:400;font-style:italic;font-display:swap}

:root{
  --cream:#FBF4E4; --paper:#FFFDF7; --paper2:#F5EBD7;
  --ink:#2E2A23; --ink2:#4A4134; --muted:#7D6E5A; --faint:#A4937D;
  --brass:#B08A4F; --brass2:#D8B878; --brass-soft:rgba(176,138,79,.32);
  --mint:#9CC9B3; --mint2:#6FA98C; --mint-ink:#3F715D; --mint-soft:rgba(156,201,179,.22);
  --coral:#E4775E; --coral2:#C95942; --coral-soft:rgba(228,119,94,.15);
  --serif:"Noto Serif SC","Cormorant Garamond",Georgia,"SimSun",serif;
  --display:"Cinzel","Noto Serif SC",Georgia,serif;
  --old:"IM Fell English","Cormorant Garamond",Georgia,serif;
  --script:"Pinyon Script","Cormorant Garamond",cursive;
  --sans:"Noto Sans SC","Microsoft YaHei","Segoe UI",sans-serif;
}

*{box-sizing:border-box}
html,body{background:var(--cream)}
html,body,#root,.stApp{height:100%!important;min-height:100vh}
#root{display:flex;flex-direction:column}
.stApp{
  position:relative; isolation:isolate; color:var(--ink)!important; font-family:var(--sans);
  background:
    radial-gradient(1100px 520px at 8% -4%, rgba(156,201,179,.26), transparent 62%),
    radial-gradient(900px 460px at 96% 2%, rgba(228,119,94,.14), transparent 60%),
    radial-gradient(800px 500px at 55% 104%, rgba(216,184,120,.18), transparent 65%),
    linear-gradient(180deg,#FDF8EC 0%,#FAF1E0 58%,#F5E9D3 100%)!important;
}
.stApp::before{
  content:""; position:fixed; inset:0; z-index:-2; pointer-events:none;
  background:url("/app/static/world/nouveau/morris-daisy.jpg") center/560px auto repeat;
  opacity:.085; mix-blend-mode:multiply;
}
.stApp::after{
  content:""; position:fixed; inset:0; z-index:-1; pointer-events:none;
  background:
    radial-gradient(1200px 600px at 50% 40%, transparent 55%, rgba(120,90,45,.08) 100%);
}
[data-testid="stToolbar"],#MainMenu,footer{visibility:hidden;height:0}
header[data-testid="stHeader"]{display:none}
[data-testid="stDecoration"]{display:none}
.block-container{padding:1.6rem 2.6rem 4.2rem;max-width:1440px}
h1,h2,h3,h4{font-family:var(--serif)!important;color:var(--ink)!important;letter-spacing:.01em;line-height:1.25}
h1{font-size:3.4rem}h2{font-size:2.6rem}h3{font-size:1.35rem;font-weight:700}h4{font-size:1.08rem}
p,li,label,span,div{font-family:var(--sans)}
a{color:var(--coral2)!important;text-decoration-color:var(--brass-soft);text-underline-offset:3px}
hr{border:none!important;border-top:1px solid var(--brass-soft)!important;margin:1.1rem 0!important}
::selection{background:rgba(228,119,94,.25)}

/* ---------- rail ---------- */
section[data-testid="stSidebar"]{
  width:132px!important;min-width:132px!important;max-width:132px!important;
  background:
    linear-gradient(180deg, rgba(255,251,241,.92), rgba(247,238,220,.92)),
    url("/app/static/world/nouveau/morris-daisy.jpg") center/320px auto repeat!important;
  border-right:1px solid var(--brass-soft)!important;
  box-shadow:8px 0 30px rgba(90,68,35,.06);
}
section[data-testid="stSidebar"]>div{width:132px!important}
section[data-testid="stSidebar"] [data-testid="stSidebarContent"]{
  padding:10px 0 18px;align-items:center;overflow-y:auto!important;overflow-x:hidden!important;
  scrollbar-width:none;
}
section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar{display:none}
[data-testid="stSidebarCollapseButton"],[data-testid="collapsedControl"]{display:none!important}
.rail-brand{
  width:132px;text-align:center;font-family:var(--serif);font-size:29px;font-weight:700;color:var(--ink);
  letter-spacing:.14em;line-height:1.15;padding:2px 0 12px;margin:0 0 8px;position:relative;text-indent:.14em;
}
.rail-brand::before{
  content:"✦";display:block;margin:0 0 4px;font-size:9px;color:var(--coral);letter-spacing:0;text-indent:0;
  animation:twinkle 4.5s ease-in-out infinite alternate;
}
.rail-brand::after{
  content:"Nightvoyage";display:block;margin-top:7px;font-family:var(--script);font-size:14px;font-weight:400;
  color:var(--brass);letter-spacing:.01em;text-indent:0;line-height:1.2;
}
section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"]{gap:2px!important}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-bottom:0!important}
section[data-testid="stSidebar"] div[data-testid="stElementContainer"]{width:100%!important}
section[data-testid="stSidebar"] div[data-testid="stButton"]{
  margin:2px 0!important;width:100%!important;display:flex!important;justify-content:center!important;
}
section[data-testid="stSidebar"] div[data-testid="stButton"]>button{
  width:116px!important;min-width:116px!important;height:38px!important;min-height:38px!important;
  padding:0 10px 0 11px!important;border-radius:12px!important;background:transparent!important;
  border:1px solid transparent!important;color:var(--ink2)!important;
  display:flex!important;align-items:center!important;justify-content:flex-start!important;
  box-shadow:none!important;
  transition:transform .22s cubic-bezier(.2,.8,.2,1),color .22s,border-color .22s,background .22s,box-shadow .22s!important;
}
section[data-testid="stSidebar"] div[data-testid="stButton"]>button p{
  display:flex!important;align-items:center!important;gap:9px!important;margin:0!important;
  font-family:var(--serif)!important;font-size:13.5px!important;font-weight:600!important;line-height:1!important;
  letter-spacing:.08em!important;white-space:nowrap;
}
section[data-testid="stSidebar"] div[data-testid="stButton"]>button p::before{
  display:inline-flex!important;align-items:center!important;justify-content:center!important;
  width:25px;height:25px;flex:0 0 25px;border-radius:50%;
  font-family:var(--serif)!important;font-size:12.5px!important;font-weight:600!important;letter-spacing:0!important;
  color:var(--brass)!important;background:rgba(255,253,247,.55);border:1px solid rgba(176,138,79,.36);
  transition:background .22s,color .22s,border-color .22s,box-shadow .22s;
}
.st-key-rail-hall button p::before{content:"厅"}
.st-key-rail-worlds button p::before{content:"书"}
.st-key-rail-chars button p::before{content:"角"}
.st-key-rail-rules button p::before{content:"规"}
.st-key-rail-mods button p::before{content:"模"}
.st-key-rail-plugins button p::before{content:"插"}
.st-key-rail-create button p::before{content:"创"}
.st-key-rail-tutorial button p::before{content:"学"}
.st-key-rail-manual button p::before{content:"典"}
.st-key-rail-me button p::before{content:"我"}
section[data-testid="stSidebar"] div[data-testid="stButton"]>button:hover{
  color:var(--mint-ink)!important;border-color:rgba(111,169,140,.45)!important;
  background:rgba(156,201,179,.12)!important;transform:translateX(2px)!important;
  box-shadow:0 5px 14px rgba(80,120,100,.1)!important;
}
section[data-testid="stSidebar"] div[data-testid="stButton"]>button:hover p::before{
  background:rgba(156,201,179,.22);border-color:rgba(111,169,140,.5);color:var(--mint-ink);
}
section[data-testid="stSidebar"] div[data-testid="stButton"]>button[kind="primary"]{
  color:var(--coral2)!important;border-color:var(--brass2)!important;
  background:linear-gradient(135deg,rgba(255,253,247,.96),rgba(247,231,207,.9))!important;
  box-shadow:0 0 0 3px rgba(228,119,94,.1),0 7px 18px rgba(160,90,60,.14)!important;
  animation:halo 4.6s ease-in-out infinite!important;
}
section[data-testid="stSidebar"] div[data-testid="stButton"]>button[kind="primary"] p::before{
  background:linear-gradient(145deg,var(--coral),var(--coral2))!important;color:#FFF9EF!important;
  border-color:rgba(255,255,255,.4)!important;box-shadow:0 3px 8px rgba(180,80,55,.25);
}
section[data-testid="stSidebar"] div[data-testid="stButton"]>button[kind="primary"]:hover{
  color:var(--coral2)!important;border-color:var(--brass2)!important;
  background:linear-gradient(135deg,rgba(255,253,247,.98),rgba(248,231,207,.95))!important;
  transform:translateX(0) scale(1.015)!important;box-shadow:0 0 0 3px rgba(228,119,94,.13),0 9px 20px rgba(160,90,60,.17)!important;
}

/* ---------- page head ---------- */
.pagehead{
  display:flex;align-items:flex-end;justify-content:space-between;gap:22px;
  border-bottom:1px solid var(--brass-soft);padding:0 0 14px;margin:0 0 24px;position:relative;
}
.pagehead::after{
  content:"";position:absolute;left:0;bottom:-1px;width:128px;height:2px;
  background:linear-gradient(90deg,var(--coral),var(--brass2),transparent);
}
.pagehead .ph-t{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap}
.pagehead .ph-t b{font-family:var(--serif);font-size:1.52rem;color:var(--ink);font-weight:700;letter-spacing:.1em}
.pagehead .ph-t span{font-family:var(--display);font-size:9.5px;letter-spacing:.28em;color:var(--brass);text-transform:uppercase}
.pagehead .ph-r{font-family:var(--old);font-size:.78rem;letter-spacing:.08em;color:var(--muted);text-align:right;line-height:1.6}

/* ---------- buttons ---------- */
div[data-testid="stButton"]>button{
  color:var(--ink)!important;border:1px solid var(--brass-soft)!important;border-radius:10px!important;
  font-family:var(--sans)!important;font-size:.82rem!important;letter-spacing:.03em!important;
  padding:.42rem .85rem!important;min-height:38px!important;
  background-image:
    linear-gradient(110deg, transparent 34%, rgba(255,255,255,.6) 50%, transparent 66%),
    linear-gradient(180deg, rgba(255,253,247,.98), rgba(249,239,222,.92))!important;
  background-size:220% 100%, 100% 100%!important;background-position:120% 0, 0 0!important;
  box-shadow:0 3px 10px rgba(90,68,35,.08), inset 0 1px 0 rgba(255,255,255,.9)!important;
  transition:transform .18s cubic-bezier(.2,.8,.2,1),box-shadow .25s,border-color .25s,color .25s!important;
}
div[data-testid="stButton"]>button p{font-size:inherit!important;margin:0;line-height:1.35}
div[data-testid="stButton"]>button:hover{
  color:var(--coral2)!important;border-color:var(--coral)!important;transform:translateY(-1px);
  background-position:-40% 0, 0 0!important;animation:sheen 1.25s ease;
  box-shadow:0 8px 22px rgba(200,90,60,.16), inset 0 1px 0 rgba(255,255,255,.95)!important;
}
div[data-testid="stButton"]>button:active{transform:translateY(0) scale(.985)}
div[data-testid="stButton"]>button:focus{box-shadow:0 0 0 3px rgba(228,119,94,.18)!important;outline:none!important}
div[data-testid="stButton"]>button[kind="primary"]{
  color:#FFF9EF!important;border-color:rgba(165,66,40,.55)!important;font-weight:600!important;
  background-image:
    linear-gradient(110deg, transparent 34%, rgba(255,255,255,.32) 50%, transparent 66%),
    linear-gradient(135deg,#EA896C 0%,#D9664C 52%,#C4523A 100%)!important;
  box-shadow:0 8px 22px rgba(200,90,60,.26), inset 0 1px 0 rgba(255,255,255,.3)!important;
}
div[data-testid="stButton"]>button[kind="primary"]:hover{color:#FFFDF8!important;border-color:var(--coral)!important}
div[data-testid="stButton"]>button[kind="primary"] p{font-weight:600}
div[data-testid="stFormSubmitButton"] button{width:100%}

/* ---------- hero ---------- */
.hero{
  position:relative;overflow:hidden;border:1px solid var(--brass-soft);border-radius:18px;
  padding:48px 54px 42px;margin:0 0 22px;
  background:linear-gradient(135deg, rgba(255,252,244,.94), rgba(255,247,232,.72));
  box-shadow:0 22px 55px rgba(90,68,35,.13), inset 0 1px 0 rgba(255,255,255,.9);
  backdrop-filter:blur(14px);
  animation:rise .7s cubic-bezier(.2,.8,.2,1) both;
}
.hero::before{
  content:"";position:absolute;right:-7%;top:-22%;width:56%;height:154%;pointer-events:none;
  background:url("/app/static/world/nouveau/talwin-endpaper.jpg") center/cover no-repeat;
  opacity:.42;filter:saturate(.9) contrast(1.02);
  -webkit-mask-image:linear-gradient(105deg, transparent 4%, rgba(0,0,0,.3) 30%, #000 62%);
  mask-image:linear-gradient(105deg, transparent 4%, rgba(0,0,0,.3) 30%, #000 62%);
  animation:breathe 16s ease-in-out infinite alternate;
}
.hero::after{
  content:"";position:absolute;inset:0;pointer-events:none;z-index:0;
  background:
    radial-gradient(circle at 62% 22%, rgba(255,255,255,.95) 0 1.4px, transparent 2.4px),
    radial-gradient(circle at 79% 64%, rgba(244,214,160,.9) 0 2px, transparent 3.2px),
    radial-gradient(circle at 48% 82%, rgba(255,255,255,.9) 0 1px, transparent 2px),
    radial-gradient(circle at 88% 30%, rgba(228,119,94,.55) 0 1.2px, transparent 2.2px);
  animation:twinkle 6.5s ease-in-out infinite alternate;
}
.hero-grid{display:grid;grid-template-columns:1.55fr 1fr;gap:46px;align-items:center;position:relative;z-index:1}
.hero h1{font-family:var(--serif);font-size:clamp(2.8rem,4.6vw,4.1rem);line-height:1.14;margin:.3rem 0 .85rem;font-weight:700}
.hero h1 .hl{
  color:var(--coral2);
  background:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 300 18' preserveAspectRatio='none'><path d='M4 9 C58 2, 92 15, 150 8 S240 2, 296 10' fill='none' stroke='%23E4775E' stroke-width='2.4' stroke-linecap='round'/></svg>") bottom/100% 12px no-repeat;
  padding-bottom:12px;
}
.hero .script{font-family:var(--script);font-size:1.35rem;color:var(--brass);letter-spacing:.02em;margin-bottom:2px;line-height:1.2}
.hero p{font-family:var(--serif)!important;color:var(--ink2)!important;max-width:690px;line-height:2.05;font-size:1rem;margin:0;letter-spacing:.01em}
.hero .hero-quote{font-family:var(--old);font-style:italic;color:var(--muted);font-size:.86rem;margin-top:16px;letter-spacing:.03em}
.hero-spec{
  border-left:1px solid var(--brass-soft);padding:16px 18px 16px 26px;
  background:rgba(255,252,244,.86);
  border-radius:14px;
  box-shadow:0 8px 24px rgba(90,68,35,.08), inset 0 1px 0 rgba(255,255,255,.8);
  backdrop-filter:blur(8px);
}
.hr-row{display:flex;justify-content:space-between;gap:12px;padding:9px 0;
  border-bottom:1px dashed rgba(176,138,79,.34);font-family:var(--display);font-size:9.5px;
  letter-spacing:.2em;color:var(--muted);text-transform:uppercase}
.hr-row b{font-family:var(--serif);font-size:1.05rem;letter-spacing:.02em;color:var(--coral2);font-weight:700;font-variant-numeric:tabular-nums}
.hr-note{margin-top:12px;font-family:var(--old);font-style:italic;font-size:.8rem;line-height:1.75;color:var(--muted)}
.howto{display:flex;flex-wrap:wrap;gap:26px;align-items:center;margin:0 0 22px;padding:11px 2px;
  border-top:1px solid var(--brass-soft);border-bottom:1px solid var(--brass-soft);
  font-size:.78rem;letter-spacing:.04em;color:var(--muted)}
.howto b{font-family:var(--display);color:var(--coral2);font-weight:600;letter-spacing:.18em;text-transform:uppercase}
.howto span{position:relative;padding-left:2px;font-family:var(--serif);color:var(--ink2)}

/* ---------- world rows ---------- */
.section-h{display:flex;align-items:center;gap:12px;margin:32px 0 14px}
.section-h::before{content:"❧";font-size:1.05rem;line-height:1;color:var(--coral);transform:rotate(-8deg)}
.section-h::after{content:"";flex:1;height:1px;background:linear-gradient(90deg,var(--brass-soft),transparent)}
.section-h span{font-family:var(--display);font-size:10.5px;letter-spacing:.22em;color:var(--brass);text-transform:uppercase;font-weight:600}
.wrow{
  display:grid;grid-template-columns:54px 300px 1fr;gap:28px;align-items:center;
  border-top:0;border-bottom:1px solid rgba(176,138,79,.25);padding:28px 0;
  transition:background .35s ease;border-radius:10px;
}
.wrow:hover{background:linear-gradient(90deg, rgba(255,255,255,.35), rgba(255,250,240,.12))}
.wrow .no{font-family:var(--display);color:var(--coral);opacity:.9;font-size:13px;letter-spacing:.1em}
.wrow .cover,.wrow img.cover{
  width:100%;height:176px;object-fit:cover;border:1px solid rgba(176,138,79,.45)!important;
  border-radius:4px!important;padding:5px;background:rgba(255,253,247,.9);
  box-shadow:0 12px 30px rgba(90,68,35,.18), 0 0 0 1px rgba(255,255,255,.6) inset;
  filter:saturate(.96) contrast(1.01);transition:transform .45s cubic-bezier(.2,.8,.2,1), box-shadow .45s;
}
.wrow:hover .cover{transform:translateY(-2px) rotate(-.35deg);box-shadow:0 18px 42px rgba(90,68,35,.24)}
.wrow h3{font-family:var(--serif);font-size:1.85rem;margin:0 0 4px;font-weight:700;letter-spacing:.02em}
.wrow p{margin:0;color:var(--ink2)!important;font-size:.87rem;line-height:1.8;max-width:760px;font-family:var(--serif)}
.wrow p[style],.wrow p.blurb{color:var(--muted)!important;font-size:.88rem!important}
.wrow .tags{margin-top:9px}

/* ---------- tags & chips ---------- */
.tag{display:inline-block;border:1px solid rgba(176,138,79,.42)!important;color:var(--ink2)!important;border-radius:4px;
  padding:2px 8px!important;font-family:var(--sans)!important;font-size:10.5px!important;letter-spacing:.05em;
  margin:0 6px 5px 0;background:rgba(255,253,247,.55)!important}
.tag.on{border-color:var(--coral)!important;color:#FFF9EF!important;background:var(--coral)!important}
.chip{display:inline-block;border:1px solid var(--brass-soft);padding:2px 8px;margin:0 5px 5px 0;
  font-size:10.5px;color:var(--muted);background:rgba(255,253,247,.5);border-radius:4px}
.kicker{font-family:var(--display)!important;font-size:10px!important;letter-spacing:.24em!important;color:var(--brass)!important;text-transform:uppercase;font-weight:600}
.sub{color:var(--muted)!important;font-size:.86rem;line-height:1.78;font-family:var(--serif)}

/* ---------- acrylic panels / cards ---------- */
.card{
  position:relative;border:1px solid var(--brass-soft)!important;border-radius:14px!important;
  padding:18px 18px!important;background:linear-gradient(155deg, rgba(255,252,244,.86), rgba(255,247,232,.58))!important;
  box-shadow:0 12px 30px rgba(90,68,35,.08), inset 0 1px 0 rgba(255,255,255,.85)!important;
  backdrop-filter:blur(12px);transition:transform .3s cubic-bezier(.2,.8,.2,1), box-shadow .3s;
}
.card:hover{transform:translateY(-2px);box-shadow:0 18px 42px rgba(90,68,35,.14), inset 0 1px 0 rgba(255,255,255,.9)!important}
.card::before{content:"❧";position:absolute;right:14px;top:8px;left:auto;width:auto;height:auto;
  border:0;font-size:14px;color:rgba(228,119,94,.42);pointer-events:none}
.card::after{display:none!important}
.card h3{font-family:var(--serif);font-size:1.08rem;font-weight:700}
.panelbox,div[data-testid="stVerticalBlockBorderWrapper"]{
  background:linear-gradient(160deg, rgba(255,252,244,.86), rgba(255,248,234,.62))!important;
  border:1px solid var(--brass-soft)!important;border-radius:16px!important;padding:14px 16px!important;
  margin-bottom:12px;box-shadow:0 12px 30px rgba(90,68,35,.08), inset 0 1px 0 rgba(255,255,255,.85)!important;
  backdrop-filter:blur(12px);
}
.ph{display:flex;justify-content:space-between;align-items:baseline;border-bottom:1px solid rgba(176,138,79,.3)!important;padding-bottom:7px;margin-bottom:10px}
.ph b{font-family:var(--display)!important;font-size:10px!important;letter-spacing:.2em!important;color:var(--coral2)!important;font-weight:600!important}
.ph i{font-family:var(--old)!important;font-style:italic;font-size:.78rem!important;color:var(--muted)!important}
.ph p,.ph span{display:inline;margin:0}

/* ---------- world banner / book ---------- */
.banner{position:relative;border:1px solid rgba(176,138,79,.55);overflow:hidden;border-radius:16px;min-height:260px;
  background:#1d1712;box-shadow:0 20px 48px rgba(60,45,20,.2), inset 0 0 0 1px rgba(255,255,255,.07);margin-bottom:8px}
.banner img{width:100%;height:300px;object-fit:cover;display:block;filter:saturate(.94) brightness(.86)}
.banner .shade{position:absolute;inset:0;background:linear-gradient(90deg, rgba(24,18,12,.94) 0%, rgba(28,21,14,.68) 46%, rgba(35,26,17,.16) 100%)}
.banner .txt{position:absolute;left:30px;bottom:24px;right:30px}
.banner .kicker{color:var(--brass2)!important;letter-spacing:.26em}
.banner h2{font-family:var(--serif);font-size:2.75rem;margin:.15rem 0 .3rem;color:#FFF7E8!important;text-shadow:0 3px 18px rgba(0,0,0,.55);font-weight:700}
.banner .sub{color:#EADCC4!important;font-size:.92rem;font-family:var(--serif)}
.banner .meta{position:absolute;right:24px;top:18px;font-family:var(--display);font-size:9.5px;letter-spacing:.22em;color:#E8D3AE}
.banner .tags .tag{border-color:rgba(255,236,204,.35)!important;color:#F4E4C9!important;background:rgba(28,20,12,.38)!important}
.banner.scene{min-height:170px}
.banner.scene img{height:170px}
.banner.scene .txt{bottom:14px;left:24px}
.banner.scene h2{font-size:1.85rem;margin:.1rem 0 .2rem}
.banner.scene .sub{font-size:.82rem}
.banner.scene .tags{margin-top:6px!important}

.book-txt p{font-family:var(--serif)!important;font-size:1.02rem!important;line-height:2.1!important;color:var(--ink2)!important;margin:.25rem 0 1rem;letter-spacing:.01em}
.book-txt .lead{border-left:2px solid var(--coral)!important;padding-left:16px;color:var(--ink)!important;font-size:1.07rem!important}
.fact{border:0!important;border-bottom:1px dashed rgba(176,138,79,.36)!important;background:transparent!important;padding:14px 0!important;margin:0!important}
.fact b{color:var(--ink)!important;font-family:var(--serif);font-size:1.08rem;font-weight:700}
.fact .why{color:var(--muted)!important;font-size:.85rem;line-height:1.8;margin-top:5px;font-family:var(--serif)}
.loc{border-top:0!important;border-bottom:1px dashed rgba(176,138,79,.32)!important;padding:15px 0!important}
.loc .nm{font-family:var(--serif);font-size:1.18rem;color:var(--ink);font-weight:700}
.loc .ds{color:var(--muted);font-size:.85rem;line-height:1.75;font-family:var(--serif)}
.loc .hk{color:var(--coral2);font-size:.8rem;font-style:italic;margin-top:4px;font-family:var(--serif)}
.cast{display:flex;gap:12px;align-items:flex-start;border:0!important;border-bottom:1px dashed rgba(176,138,79,.3)!important;
  background:transparent!important;padding:13px 0!important;margin:0!important}
.av{width:38px!important;height:38px!important;border-radius:50%!important;display:flex;align-items:center;justify-content:center;
  font-family:var(--serif);font-size:.96rem;color:#FFF9EF;flex:0 0 38px;font-weight:700;
  box-shadow:0 0 0 2px rgba(255,253,247,.9), 0 0 0 3px rgba(176,138,79,.35), 0 4px 12px rgba(90,68,35,.18)}
.cast .nm{font-family:var(--serif);font-size:.98rem;color:var(--ink);font-weight:700}
.cast .rl{font-family:var(--display);font-size:9.5px;color:var(--coral2);letter-spacing:.08em}
.cast .bio{font-size:.82rem;color:var(--muted);line-height:1.7;margin-top:3px;font-family:var(--serif)}

/* ---------- scene ---------- */
.scene-bar{display:flex;gap:14px;align-items:center;justify-content:space-between;border:1px solid var(--brass-soft);
  background:rgba(255,252,244,.72);padding:10px 14px;margin-bottom:10px;border-radius:12px;
  box-shadow:0 8px 22px rgba(90,68,35,.06);backdrop-filter:blur(10px)}
.scene-bar .t{font-family:var(--serif);font-size:1.05rem;color:var(--ink);font-weight:700}
.scene-bar .m{font-family:var(--display);font-size:9.5px;letter-spacing:.16em;color:var(--brass)}
.partybar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;border:1px solid var(--brass-soft);
  background:rgba(255,252,244,.66);padding:9px 13px;margin:-2px 0 12px;border-radius:12px;backdrop-filter:blur(10px)}
.partybar .lbl{font-family:var(--display);font-size:9.5px;letter-spacing:.2em;color:var(--coral2)}
.pchip{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--brass-soft);
  background:rgba(255,253,247,.72);padding:3px 9px 3px 4px;font-size:.76rem;color:var(--ink2);border-radius:20px}
.pchip i{width:21px;height:21px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;
  font-style:normal;font-size:.66rem;color:#FFF9EF;font-weight:700;font-family:var(--serif)}
.pchip em{font-style:normal;color:var(--muted);font-size:.66rem}
.pchip.me{border-color:var(--coral)}
.wmap{display:block;width:100%;max-width:680px;height:auto;border:1px solid var(--brass-soft);border-radius:12px;
  background:#F7EFDE;box-shadow:inset 0 0 32px rgba(176,138,79,.1)}
.wmap text{font-family:var(--sans);fill:#4A4134}
.wmap .cap{font-size:1.7px;letter-spacing:.12em;fill:#8B7A60}
.wmap-image{object-fit:contain;max-height:440px}
.wmap-text{position:relative;padding:20px 24px 22px;background:linear-gradient(160deg,#FBF4E4,#F3E7CF);min-height:160px}
.wmap-text .k{font-family:var(--display);font-size:9.5px;letter-spacing:.22em;color:var(--coral2);margin-bottom:10px}
.wmap-text .tx{font-family:var(--serif);font-size:.92rem;line-height:1.95;color:var(--ink2);white-space:pre-wrap;word-break:break-word}
.pempty{color:var(--faint)!important;font-size:.8rem;font-style:italic}
.rev{border-left:2px solid var(--coral);padding:2px 0 2px 11px;margin-bottom:9px;font-size:.8rem;line-height:1.75}
.rev b{color:var(--ink);font-weight:600}
.rev.warn{border-left-color:var(--coral2)}
.rev.warn b{color:var(--coral2)}
.rev .s{color:var(--muted);display:block;font-size:.76rem;margin-top:2px}

/* ---------- meters / items / memory ---------- */
.meter{margin:9px 0}
.meter .k{display:flex;justify-content:space-between;font-size:.78rem;color:var(--ink2);margin-bottom:4px;font-family:var(--serif)}
.meter .bar{height:5px;background:rgba(176,138,79,.18);border-radius:3px;overflow:hidden}
.meter .bar i{display:block;height:100%;background:linear-gradient(90deg,var(--mint2),var(--brass2));border-radius:3px;
  transition:width .6s cubic-bezier(.2,.8,.2,1)}
.item{display:flex;justify-content:space-between;border-bottom:1px dashed rgba(176,138,79,.3);padding:7px 0;font-size:.82rem;color:var(--ink2)}
.item .q{color:var(--coral2);font-size:.74rem}
.empty{color:var(--faint)!important;font-size:.8rem;font-style:italic}
.mem{font-size:.78rem;line-height:1.72;color:var(--ink2);border-left:2px solid var(--mint2);padding-left:10px;margin-bottom:8px;font-family:var(--serif)}
.mem b{color:var(--coral2);font-weight:600}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.grid2{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}

/* ---------- inputs / forms / tabs / expander ---------- */
input,textarea,[data-baseweb="select"]{font-family:var(--sans)!important}
[data-testid="stTextInput"] input,[data-testid="stTextArea"] textarea{
  background:rgba(255,253,247,.92)!important;color:var(--ink)!important;border:1px solid var(--brass-soft)!important;
  border-radius:10px!important;box-shadow:inset 0 2px 4px rgba(90,68,35,.05)!important;
}
[data-testid="stTextInput"] input:focus,[data-testid="stTextArea"] textarea:focus{
  border-color:var(--coral)!important;box-shadow:0 0 0 3px rgba(228,119,94,.14)!important
}
[data-baseweb="select"]>div{background:rgba(255,253,247,.92)!important;color:var(--ink)!important;
  border-color:var(--brass-soft)!important;border-radius:10px!important}
[data-baseweb="select"] svg{color:var(--muted)}
div[data-testid="stForm"]{border:1px solid var(--brass-soft)!important;
  background:linear-gradient(155deg, rgba(255,252,244,.82), rgba(255,247,232,.58))!important;
  padding:20px!important;border-radius:16px!important;box-shadow:0 12px 30px rgba(90,68,35,.08)!important;backdrop-filter:blur(12px)}
div[data-testid="stExpander"]{border:1px solid var(--brass-soft)!important;border-radius:12px!important;
  background:rgba(255,252,244,.55)!important;overflow:hidden}
div[data-testid="stExpander"] summary{font-family:var(--serif);color:var(--ink2)}
.stTabs [data-baseweb="tab-list"]{gap:26px;border-bottom:1px solid var(--brass-soft)}
.stTabs [data-baseweb="tab"]{color:var(--muted);font-size:.86rem;padding:8px 0;font-family:var(--serif)}
.stTabs [aria-selected="true"]{color:var(--coral2)!important;font-weight:700}
.stTabs [data-baseweb="tab-highlight"]{background:var(--coral)!important;height:2px}
label,[data-testid="stWidgetLabel"] p{color:var(--ink2)!important;font-size:.82rem!important}
[data-testid="stCaptionContainer"]{color:var(--muted)!important}
[data-testid="stAlert"]{border-radius:12px!important;border:1px solid var(--brass-soft)!important;
  background:rgba(255,250,238,.8)!important;color:var(--ink2)!important}
div[data-testid="stPopover"] button{border:1px solid var(--brass-soft)!important;border-radius:10px!important;
  background:rgba(255,252,244,.8)!important;color:var(--ink)!important}
div[data-testid="stPopoverBody"]{background:#FFFDF7!important;border:1px solid var(--brass-soft)!important;
  border-radius:14px!important;max-width:400px;padding:16px!important;box-shadow:0 18px 48px rgba(80,60,30,.2)!important}
div[data-testid="stPopoverBody"]:has(.wmap){max-width:600px!important;min-width:500px!important}
[data-testid="stChatInput"],[data-testid="stChatInput"] textarea{background:rgba(255,253,247,.9)!important;color:var(--ink)!important;border-color:var(--brass-soft)!important}

/* ---------- plugin rows ---------- */
.plrow{display:flex;gap:12px;align-items:flex-start;padding:13px 2px;border-bottom:1px dashed rgba(176,138,79,.32)}
.plrow .pl-ico{font-size:1.1rem;line-height:1.5;width:24px;flex:0 0 24px;text-align:center}
.plrow b{display:block;font-family:var(--serif);font-size:1rem;color:var(--ink);margin-bottom:2px}
.plrow span{display:block;font-family:var(--serif);font-size:.82rem;line-height:1.7;color:var(--muted)}

/* ---------- animation ---------- */
@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
@keyframes sheen{0%{background-position:120% 0,0 0}100%{background-position:-80% 0,0 0}}
@keyframes breathe{0%{transform:scale(1) translateY(0)}100%{transform:scale(1.035) translateY(-6px)}}
@keyframes twinkle{0%{opacity:.2}50%{opacity:.85}100%{opacity:.35}}
@keyframes halo{0%,100%{box-shadow:0 0 0 3px rgba(228,119,94,.1),0 8px 20px rgba(160,90,60,.14)}50%{box-shadow:0 0 0 5px rgba(228,119,94,.18),0 10px 24px rgba(160,90,60,.2)}}
.wrow{animation:rise .55s cubic-bezier(.2,.8,.2,1) both}
.wrow:nth-of-type(2){animation-delay:.06s}
.wrow:nth-of-type(3){animation-delay:.12s}
.card{animation:rise .5s cubic-bezier(.2,.8,.2,1) both}
@media (max-width:1120px){
  .hero-grid{grid-template-columns:1fr;gap:24px}
  .hero-spec{border-left:0;border-top:1px solid var(--brass-soft);padding:20px 0 0;background:none}
  .hero::before{opacity:.3}
  .wrow{grid-template-columns:38px 220px 1fr;gap:20px}
  .wrow .cover,.wrow img.cover{height:136px}
  .pagehead .ph-r{display:none}
}
@media (max-width:820px){
  .block-container{padding:1.1rem 1.2rem 3rem}
  .hero{padding:30px 24px 26px}
  .wrow{grid-template-columns:30px 1fr}
  .wrow .cover,.wrow img.cover{display:none}
  .hero h1{font-size:2.5rem}
}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation:none!important;transition:none!important}
}


/* ---------- empty shelf & guide ---------- */
.emptybig{padding:34px 38px 30px;border:1px solid var(--brass-soft);border-radius:20px;background:linear-gradient(150deg,rgba(255,253,247,.94),rgba(247,238,220,.86));box-shadow:0 18px 50px rgba(90,68,35,.08);margin:8px 0 18px;position:relative;overflow:hidden}
.emptybig::after{content:"✦";position:absolute;right:26px;top:18px;font-size:20px;color:var(--brass);opacity:.45}
.emptybig h2{font-size:2rem;margin:.35rem 0 .55rem;max-width:760px}
.emptybig p.lead{font-size:1rem;line-height:1.95;color:var(--ink2);max-width:780px;margin:0}
.startcard{margin-top:22px;padding:26px 30px 24px;border:1px solid var(--brass-soft);border-radius:20px;background:linear-gradient(150deg,rgba(255,253,247,.92),rgba(247,238,220,.8));box-shadow:0 14px 40px rgba(90,68,35,.07)}
.startcard h2{font-size:1.75rem;margin:.35rem 0 .45rem}
.startcard p.lead{color:var(--ink2);line-height:1.9;max-width:820px;margin:0}
.startgrid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:18px}
.startgrid>div{border:1px solid var(--brass-soft);border-radius:14px;padding:14px 16px;background:rgba(255,253,247,.6)}
.startgrid span{display:block;font-family:var(--display);font-size:12px;letter-spacing:.16em;color:var(--coral2);margin-bottom:4px}
.startgrid b{display:block;font-family:var(--serif);font-size:1rem;margin-bottom:3px}
.startgrid em{font-style:normal;color:var(--muted);font-size:.82rem;line-height:1.7}
.guide-hero{display:grid;grid-template-columns:1.2fr .9fr;gap:0;border:1px solid var(--brass-soft);border-radius:20px;overflow:hidden;background:rgba(255,253,247,.85);box-shadow:0 16px 48px rgba(90,68,35,.08);margin-bottom:24px}
.guide-hero .gt{padding:30px 34px 26px}
.guide-hero h1{font-size:2.15rem;line-height:1.35;margin:.35rem 0 .6rem}
.guide-hero p{color:var(--ink2);line-height:1.95;margin:0}
.guide-hero .gi{min-height:260px;background-size:cover;background-position:center}
.guide-layout{display:grid;grid-template-columns:210px minmax(0,1fr);gap:26px;align-items:start}
.guide-toc{position:sticky;top:16px;border:1px solid var(--brass-soft);border-radius:16px;padding:14px 16px;background:rgba(255,253,247,.74)}
.guide-toc b{display:block;font-family:var(--display);font-size:11px;letter-spacing:.16em;color:var(--coral2);margin-bottom:8px}
.guide-toc a{display:block;padding:5px 0;font-size:.86rem;color:var(--ink2)!important;text-decoration:none;border-bottom:1px dashed rgba(176,138,79,.25)}
.guide-toc a:last-child{border-bottom:none}
.guide-toc a:hover{color:var(--coral2)!important}
.guide-chapter{margin:0 0 30px;scroll-margin-top:16px}
.guide-chapter .ch-no{font-family:var(--display);font-size:12px;letter-spacing:.18em;color:var(--coral2)}
.guide-chapter h2{font-size:1.55rem;margin:.2rem 0 .7rem;border-bottom:1px solid var(--brass-soft);padding-bottom:8px}
.guide-chapter p{line-height:1.95;color:var(--ink2);margin:.55rem 0}
.guide-chapter ul{margin:.45rem 0 .8rem;padding-left:1.2rem}
.guide-chapter li{line-height:1.9;color:var(--ink2);margin:.2rem 0}
.guide-fig{margin:14px 0 18px;border:1px solid var(--brass-soft);border-radius:14px;overflow:hidden;background:rgba(255,253,247,.75)}
.guide-fig img{display:block;width:100%;height:auto;max-height:360px;object-fit:cover}
.guide-fig figcaption{padding:8px 14px;font-size:.78rem;color:var(--muted);border-top:1px solid var(--brass-soft);background:rgba(247,238,220,.55)}
.guide-cards{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;margin:12px 0 16px}
.guide-cards>div{border:1px solid var(--brass-soft);border-radius:12px;padding:13px 15px;background:rgba(255,253,247,.62)}
.guide-cards b{display:block;font-family:var(--serif);margin-bottom:3px}
.guide-cards span{font-size:.84rem;color:var(--muted);line-height:1.75}
.guide-chapter code{font-family:Consolas,'Courier New',monospace;font-size:.84em;background:rgba(176,138,79,.12);padding:1px 5px;border-radius:4px}
.guide-tip{border-left:3px solid var(--mint2);background:rgba(156,201,179,.14);border-radius:0 12px 12px 0;padding:11px 15px;margin:12px 0;line-height:1.85;font-size:.88rem;color:var(--ink2)}
.guide-warn{border-left:3px solid var(--coral);background:rgba(228,119,94,.1);border-radius:0 12px 12px 0;padding:11px 15px;margin:12px 0;line-height:1.85;font-size:.88rem;color:var(--ink2)}
.guide-step{display:flex;gap:14px;align-items:flex-start;border:1px solid var(--brass-soft);border-radius:14px;padding:16px 18px;background:rgba(255,253,247,.68);margin-bottom:12px}
.guide-step .sn{flex:0 0 38px;height:38px;border-radius:50%;background:var(--coral);color:#fff;display:flex;align-items:center;justify-content:center;font-family:var(--display);font-size:14px}
.guide-step h3{margin:0 0 4px;font-size:1.06rem}
.guide-step p{margin:0;color:var(--ink2);line-height:1.85;font-size:.9rem}
.guide-step .tags{margin-top:8px}
@media(max-width:900px){.guide-layout{grid-template-columns:1fr}.guide-toc{position:static}.guide-hero{grid-template-columns:1fr}.startgrid{grid-template-columns:1fr}.guide-cards{grid-template-columns:1fr}}
/* ---------- v1.0.5: first-run, scene tabs, memory ---------- */
.hero.hero-compact{padding:26px 42px 24px;margin-bottom:14px}
.hero.hero-compact .hero-grid{gap:32px}
.hero.hero-compact h1{font-size:clamp(2.15rem,3.4vw,3.0rem);margin:.16rem 0 .48rem}
.hero.hero-compact h1 .hl{padding-bottom:9px}
.hero.hero-compact p{line-height:1.82;font-size:.94rem;max-width:650px}
.hero.hero-compact .hero-quote{display:none}
.hero.hero-compact .hero-spec{padding:12px 16px 12px 22px}
.hero.hero-compact .hr-row{padding:6px 0}
.hero.hero-compact .hr-note{margin-top:8px}
.startcard.compact{margin-top:0;padding:17px 24px 15px;border-radius:16px}
.startcard.compact h2{font-size:1.34rem;margin:.22rem 0 .28rem}
.startcard.compact p.lead{line-height:1.75;font-size:.9rem}
.startcard.compact .startgrid{margin-top:11px;gap:10px}
.startcard.compact .startgrid>div{padding:9px 13px}
.startcard.compact .startgrid b{font-size:.95rem}
.startcard.compact .startgrid em{font-size:.77rem;line-height:1.55}
.modechip{display:inline-block;padding:3px 10px;border-radius:999px;border:1px solid var(--brass-soft);background:rgba(255,252,244,.8);font-family:var(--display);font-size:9px;letter-spacing:.14em;color:var(--muted);margin-right:8px;white-space:nowrap}
.modechip.on{border-color:rgba(90,150,120,.45);color:#3E7A5C;background:rgba(156,201,179,.18)}
.mcard{border:1px solid var(--brass-soft);border-radius:12px;padding:10px 13px;background:rgba(255,253,247,.72);margin:0 0 8px}
.mcard-top{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.mcard-top b{font-family:var(--serif);font-size:1.02rem;color:var(--coral2);font-variant-numeric:tabular-nums}
.mcard-top span{font-family:var(--display);font-size:9.5px;letter-spacing:.1em;color:var(--muted);text-transform:uppercase}
.mcard-sum{font-family:var(--serif);color:var(--ink2);line-height:1.8;font-size:.9rem;margin-top:4px}
/* ---------- v1.0.5: scene main tabs ---------- */
.scene-panel-head{display:flex;justify-content:space-between;align-items:baseline;gap:10px;margin:2px 0 10px;flex-wrap:wrap}
.scene-panel-head .kicker{margin:0}
.scene-panel-head .sub{margin:0}
/* ---------- v1.0.6: HCI — 输入框首屏可见 ---------- */
.st-key-scene-chat [data-testid="stElementContainer"]{flex:0 0 clamp(250px,calc(100vh - 640px),560px)!important;height:clamp(250px,calc(100vh - 640px),560px)!important}
[data-testid="InputInstructions"]{display:none!important}
.mem-card{display:flex;gap:12px;border:1px solid var(--brass-soft);border-radius:12px;padding:11px 14px;background:rgba(255,253,247,.78);margin-bottom:8px;box-shadow:0 3px 10px rgba(120,90,50,.04)}
.mem-rank{font-family:var(--display);font-size:10px;letter-spacing:.08em;color:var(--brass);padding-top:3px;min-width:22px}
.mem-body{flex:1;min-width:0}
.mem-top{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-bottom:4px}
.mem-top b{font-family:var(--serif);font-size:1.05rem;color:var(--coral2);font-variant-numeric:tabular-nums}
.mem-pill{font-size:.68rem;color:var(--muted);border:1px solid var(--brass-soft);border-radius:999px;padding:1px 8px;background:rgba(255,255,255,.45);white-space:nowrap}
.mem-loc{font-size:.72rem;color:var(--faint);margin-left:auto;white-space:nowrap}
.mem-sum{font-family:var(--serif);color:var(--ink2);line-height:1.8;font-size:.92rem}
.mem-bar{height:3px;border-radius:999px;background:rgba(176,138,79,.14);margin-top:8px;overflow:hidden}
.mem-bar i{display:block;height:100%;background:linear-gradient(90deg,var(--mint),var(--coral));border-radius:999px}
.tl-item{border-left:2px solid rgba(176,138,79,.35);padding:2px 0 10px 14px;margin-left:6px;position:relative}
.tl-item::before{content:"";position:absolute;left:-5px;top:7px;width:8px;height:8px;border-radius:50%;background:var(--coral);box-shadow:0 0 0 3px rgba(255,253,247,.9)}
.tl-top{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;font-family:var(--display);font-size:9.5px;letter-spacing:.08em;color:var(--muted);text-transform:uppercase}
.tl-top b{color:var(--coral2);font-size:10px}
.tl-text{font-family:var(--serif);color:var(--ink2);line-height:1.75;font-size:.9rem;margin-top:2px}
.mod-panel{border:1px solid rgba(201,89,66,.34);border-radius:14px;padding:15px 18px 14px;background:linear-gradient(155deg,rgba(255,248,238,.96),rgba(250,235,219,.7));margin-bottom:12px}
.mod-panel h3{font-family:var(--display);font-size:1.35rem;margin:2px 0 4px;color:var(--ink)}
.mod-meta{font-family:var(--display);font-size:9.5px;letter-spacing:.1em;color:var(--muted);text-transform:uppercase;margin-bottom:8px}
.mod-pitch{font-family:var(--serif);line-height:1.85;color:var(--ink2);font-size:.94rem}
.act-row{display:flex;gap:10px;padding:7px 0;border-top:1px dashed rgba(176,138,79,.24)}
.act-row b{font-family:var(--display);font-size:10px;letter-spacing:.08em;color:var(--coral2);white-space:nowrap;padding-top:2px}
.act-row span{font-family:var(--serif);color:var(--ink2);line-height:1.7;font-size:.88rem}
.mod-sub{font-family:var(--display);font-size:9.5px;letter-spacing:.1em;color:var(--muted);text-transform:uppercase;margin:12px 0 4px}
.hook-list{margin:0;padding-left:18px;font-family:var(--serif);color:var(--ink2);line-height:1.75;font-size:.88rem}
.reward-line{font-family:var(--serif);color:var(--ink2);font-size:.88rem;margin-top:6px}
.inv-row{display:flex;align-items:center;justify-content:space-between;gap:10px;border-bottom:1px dashed rgba(176,138,79,.24);padding:8px 2px;font-family:var(--serif);color:var(--ink2)}
.inv-row b{font-weight:600}
.inv-row .q{color:var(--muted);font-size:.8rem}

/* ---------- v1.0.7: 记忆工作台 / 可恢复错误卡 ---------- */
.mem-wb-head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin:20px 0 4px;padding-top:15px;border-top:1px solid var(--brass-soft)}
.mem-wb-sum{font-family:var(--serif);font-size:.95rem;line-height:1.85;color:var(--ink2);padding:4px 2px 10px}
.mem-wb-meta{font-family:var(--display);font-size:9px;letter-spacing:.12em;color:var(--muted)}
.err-card{border:1px solid rgba(201,89,66,.5);border-radius:14px;padding:22px 26px;background:linear-gradient(155deg,rgba(255,249,238,.96),rgba(250,232,216,.8));margin:18px 0}
.err-card .err-k{font-family:var(--display);font-size:9.5px;letter-spacing:.2em;color:var(--coral2);text-transform:uppercase;margin-bottom:4px}
.err-card h3{margin:.2rem 0 .5rem}
.err-card p{font-family:var(--serif);color:var(--ink2);line-height:1.8;margin:0}
@media (max-width:900px){.hero{padding:30px 26px 28px}.hero-grid{grid-template-columns:1fr;gap:22px}.startgrid{grid-template-columns:1fr}}
</style>"""


def _save_ui_prefs() -> None:
    """界面偏好写进用户目录；失败也不影响当前会话。"""
    try:
        import local_settings as _ls
        _ls.set_ui("ui_theme", str(SS.get("ui_theme") or "cream"))
        _ls.set_ui("ui_font", str(SS.get("ui_font") or "normal"))
        _ls.set_ui("ui_motion", str(SS.get("ui_motion") or "full"))
    except Exception:  # noqa: BLE001 - 偏好读写在本地，失败静默
        pass


def _ui_prefs_css() -> str:
    """界面偏好：奶油纸 / 高对比、标准 / 大号字、完整 / 减弱动效。"""
    theme = str(SS.get("ui_theme") or "cream")
    font = str(SS.get("ui_font") or "normal")
    motion = str(SS.get("ui_motion") or "full")
    out = [
        ":focus-visible{outline:3px solid var(--coral)!important;outline-offset:2px!important}",
        "@media (prefers-reduced-motion: reduce){*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}",
    ]
    if theme == "contrast":
        out.append(
            ":root{--ink:#14110D;--ink2:#2A2218;--muted:#4B3E2D;--faint:#63543F;"
            "--brass:#72531F;--brass2:#9A7438;--brass-soft:rgba(80,58,25,.55);"
            "--coral:#C24A33;--coral2:#A63723;--mint-ink:#1F4C3E}"
            ".stApp{background:#FFFEF8!important}"
            ".stApp::before,.stApp::after{display:none!important}"
            ".hero{background:#FFFEF8!important;backdrop-filter:none!important;box-shadow:0 10px 26px rgba(50,35,10,.18)!important}"
            ".hero::before{display:none!important}"
            ".hero-spec{background:#FFFFFF!important;backdrop-filter:none!important}"
            ".card,.panelbox,.startcard,.mem-card,.guide-hero,.banner,.wrow:hover{background:#FFFFFF!important;box-shadow:none!important}"
            'section[data-testid="stSidebar"]{background:#FFF9EC!important;box-shadow:none!important}'
            'section[data-testid="stSidebar"] div[data-testid="stButton"]>button{background:#FFFFFF!important}'
            ".tag,.chip,.modechip{background:#FFFFFF!important;color:#2A2218!important;border-color:rgba(80,58,25,.5)!important}"
        )
    if font == "large":
        out.append("html{font-size:17.4px}")
    if motion == "reduce":
        out.append("*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}")
    return "\n".join(out)


_css_parts = CSS.rsplit("</style>", 1)
st.markdown(_css_parts[0] + _ui_prefs_css() + "\n</style>" + _css_parts[1] if len(_css_parts) == 2 else CSS, unsafe_allow_html=True)


def sidebar_nav() -> None:
    """左侧导航：完整中文标签 + 圆形单字徽记。"""
    active_page = SS.page
    with st.sidebar:
        st.markdown('<div class="rail-brand">夜航</div>', unsafe_allow_html=True)
        for key, label, glyph in NAV:
            on = active_page == key
            if active_page in ("world", "scene") and key == "worlds":
                on = True
            if st.button(label, key="rail-" + key,
                         type="primary" if on else "tertiary",
                         use_container_width=False):
                go(key)


def topbar() -> None:
    page = SS.page
    label = next((l for k, l, _ in NAV if k == page), "世界书")
    if page in ("world", "scene"):
        label = "世界书"
    world_name = ""
    if page in ("world", "scene", "mods") and SS.get("w") in wc.WORLD_INDEX:
        world_name = " / " + wc.WORLD_INDEX[SS.w]["name"]
    bits = []
    if wc.WORLDS:
        bits.append("WORLDS " + str(len(wc.WORLDS)).zfill(2))
        bits.append("LOCATIONS " + str(sum(_location_count(w) for w in wc.WORLDS)).zfill(2))
    else:
        bits.append("FIRST SHELF")
    bits.append("PLUGINS " + str(len(wc.PLUGINS)).zfill(2))
    bits.append("EVENT-SOURCED")
    st.markdown(
        '<div class="pagehead"><div class="ph-t"><b>' + esc(label + world_name) +
        '</b><span>WORLDBOOK ENGINE / D&amp;D</span></div>'
        '<div class="ph-r">' + " · ".join(bits) + '</div></div>', unsafe_allow_html=True)


def back(label: str, page: str, **kw) -> None:
    if st.button("← " + label, key="back-" + page + "-" + str(sorted(kw.items()))):
        go(page, **kw)


def section(text: str) -> None:
    st.markdown('<div class="section-h"><span>' + esc(text) + '</span></div>', unsafe_allow_html=True)


def publish_entry(label: str, kind: str) -> None:
    c1, c2 = st.columns([3.6, 1.0])
    with c2:
        if st.button("＋ " + label, key="pub-" + kind, use_container_width=True):
            go("create", kind=kind)


def _lines(text: str) -> list[str]:
    return [x.strip() for x in (text or "").splitlines() if x.strip()]


def _rows(text: str, n: int) -> list[list[str]]:
    out = []
    for line in _lines(text):
        parts = [x.strip() for x in line.split("|")]
        parts += [""] * (n - len(parts))
        out.append(parts[:n])
    return out


# =====================================================================
# 一、世界大厅
# =====================================================================
def page_hall() -> None:
    empty = not wc.WORLDS
    if empty:
        st.markdown(
            '<div class="hero hero-compact"><div class="hero-grid"><div>'
            '<div class="script">A Library of Imagined Worlds</div>'
            '<div class="kicker">01 — THE FIRST SHELF / 第一本书</div>'
            '<h1>写下第一本，<br><span class="hl">再走进去。</span></h1>'
            '<p>书架上还没有书。写下一座城、一条规矩、一个你想带进去的人——然后让引擎替你记住之后发生的每一件事。谁在掌权，谁在暗处记账，哪一句话会在第三幕要你的命，都会留在书脊里。</p>'
            '</div><div class="hero-spec">'
            '<div class="hr-row"><span>ENGINE / 引擎</span><b>v' + APP_VERSION + '</b></div>'
            '<div class="hr-row"><span>PLUGINS / 插件</span><b>' + str(len(wc.PLUGINS)).zfill(2) + '</b></div>'
            '<div class="hr-row"><span>MEMORY / 记忆</span><b>READY</b></div>'
            '<div class="hr-row"><span>D20 / 判定</span><b>READY</b></div>'
            '<div class="hr-note">书架空着，因为第一本书该由你来写。</div>'
            '</div></div></div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="startcard compact">'
            '<div class="kicker">THE FIRST SHELF / 第一本书</div>'
            '<h2>书架上还没有书，正好由你来写第一本。</h2>'
            '<p class="lead">引擎已经装好：六栏世界书、D20 判定、角色卡、模组、插件与事件记忆都在。'
            '写下一个地方，带一个人走进去；关掉程序再回来，他们仍然记得。</p>'
            '<div class="startgrid">'
            '<div><span>01</span><b>写一本世界书</b><em>名字、背景、规矩、地点、传说，还可附文字或图片地图。</em></div>'
            '<div><span>02</span><b>做一个角色</b><em>写一句身份、三项属性与装备；也可以只带一个旅人进去。</em></div>'
            '<div><span>03</span><b>走进第一个地点</b><em>每个回合都会存进事件流水，关系与记忆跟着世界一起长大。</em></div>'
            '</div></div>', unsafe_allow_html=True)
        e1, e2, e3 = st.columns([1.35, 1.15, 2.4])
        with e1:
            if st.button("写第一本世界书 →", key="hall-empty-create", type="primary", use_container_width=True):
                SS.kind = "worldbook"
                go("create")
        with e2:
            if st.button("打开新手教程", key="hall-empty-tutorial", use_container_width=True):
                go("tutorial")
        with e3:
            st.markdown('<div class="sub" style="padding-top:9px">第一次用？教程会带你用示例世界走完第一局；也可以先翻说明书。</div>', unsafe_allow_html=True)
        st.markdown('<div class="howto" style="margin-top:14px"><b>怎么开始</b>'
                    '<span>01&nbsp; 用示例或自己写一本世界书</span>'
                    '<span>02&nbsp; 选一张角色卡，或当场自己写一个</span>'
                    '<span>03&nbsp; 挑个地点走进去，说第一句话</span></div>',
                    unsafe_allow_html=True)
    else:
        st.markdown(
            '<div class="hero"><div class="hero-grid"><div>'
            '<div class="script">A Library of Imagined Worlds</div>'
            '<div class="kicker">01 — WORLD SELECT / 书架</div>'
            '<h1>挑一本书，<br><span class="hl">再走进去。</span></h1>'
            '<p>这不是一间聊天室，而是一座有年表、有势力、有规矩的藏书楼。每一个世界都是一本厚书：谁在掌权，谁在暗处记账，哪一条规矩会在第三幕要你的命，全都写在纸页上。你带着自己的角色走进去，说过的话、欠下的人情、结下的仇怨，都会被同一套记忆引擎逐条记下——关掉页面再回来，他们仍然认得你。</p>'
            '<div class="hero-quote">“Every world is a book; every choice, a page.”</div>'
            '</div><div class="hero-spec">'
            '<div class="hr-row"><span>WORLDS / 世界</span><b>' + str(len(wc.WORLDS)).zfill(2) + '</b></div>'
            '<div class="hr-row"><span>LOCATIONS / 地点</span><b>' + str(sum(_location_count(w) for w in wc.WORLDS)) + '</b></div>'
            '<div class="hr-row"><span>MODULES / 模组</span><b>' + str(len(wc.MODULES)).zfill(2) + '</b></div>'
            '<div class="hr-row"><span>PLUGINS / 插件</span><b>' + str(len(wc.PLUGINS)).zfill(2) + '</b></div>'
            '<div class="hr-row"><span>ENGINE / 引擎</span><b>v' + APP_VERSION + '</b></div>'
            '<div class="hr-note">先挑世界，再挑身份。每一本都从第一页开始，你写下的每一句，都会留在书脊里。</div>'
            '</div></div></div>', unsafe_allow_html=True)
        st.markdown('<div class="howto"><b>怎么开始</b>'
                    '<span>01&nbsp; 挑一本世界书，把世界观读完</span>'
                    '<span>02&nbsp; 选一张角色卡，或当场自己写一个</span>'
                    '<span>03&nbsp; 挑个地点走进去，说第一句话</span></div>',
                    unsafe_allow_html=True)
        cta = st.columns([1, 4])[0]
        with cta:
            if st.button("创建一本世界 →", key="hall-create", type="primary", use_container_width=True):
                SS.kind = "worldbook"
                go("create")
        c1, c2 = st.columns([2.5, 1.0])
        with c1:
            section("AVAILABLE WORLDS / " + str(len(wc.WORLDS)) + " 本已开放")
            for idx, w in enumerate(wc.WORLDS, start=1):
                cover = cover_uri(w["id"])
                rounds = engine(w["id"]).messages()
                rnd = sum(1 for m in rounds if m.get("role") == "user")
                img = ('<img class="cover" src="' + cover + '" alt="">') if cover else \
                      '<div class="cover" style="display:flex;align-items:center;justify-content:center;color:#7a6a52">封面待生成</div>'
                st.markdown(
                    '<div class="wrow"><div class="no">' + str(idx).zfill(2) + '</div>' + img +
                    '<div><h3>' + esc(w["name"]) + '</h3>'
                    '<p>' + esc(w["subtitle"]) + '</p>'
                    '<div class="tags">' + "".join('<span class="tag">' + esc(t) + '</span>' for t in w["tags"]) +
                    '<span class="tag">传说 ' + str(len(w["worldbook"].get("lore", []))) + ' 条</span>'
                    '<span class="tag">地点 ' + str(_location_count(w)) + ' 处</span>'
                    '<span class="tag">角色 ' + str(len(w["npcs"])) + '</span>'
                    '<span class="tag">已走 ' + str(rnd) + ' 回合</span></div>'
                    '<p class="blurb" style="margin-top:7px">' + esc(w["blurb"]) + '</p></div></div>',
                    unsafe_allow_html=True)
                b1, b2, b3, b4 = st.columns([1.0, 1.0, 1.0, 1.0])
                with b1:
                    if st.button("翻开 →", key="open-" + w["id"], use_container_width=True):
                        go("world", w=w["id"])
                with b2:
                    if st.button("世界书", key="wb-" + w["id"], use_container_width=True):
                        go("world", w=w["id"])
                with b3:
                    if st.button("角色", key="ch-" + w["id"], use_container_width=True):
                        go("chars", w=w["id"])
                with b4:
                    if st.button("模组", key="mod-" + w["id"], use_container_width=True):
                        go("mods", w=w["id"])
        with c2:
            section("SYSTEM / 当前配置")
            p = profile()
            st.markdown('<div class="spec">'
                        '<div class="row"><span>玩家</span><b>' + esc(p["name"]) + '</b></div>'
                        '<div class="row"><span>主色</span><b style="color:' + p["color"] + '">' + p["color"] + '</b></div>'
                        '<div class="row"><span>规则书</span><b>' + esc(next((r["name"] for r in wc.RULESETS if r["id"] == p["ruleset"]), "核心 D20")) + '</b></div>'
                        '<div class="row"><span>世界</span><b>' + str(len(wc.WORLDS)).zfill(2) + '</b></div>'
                        '<div class="row"><span>地点</span><b>' + str(sum(_location_count(w) for w in wc.WORLDS)) + '</b></div>'
                        '<div class="row"><span>模组</span><b>' + str(len(wc.MODULES)) + '</b></div>'
                        '<div class="row"><span>插件</span><b>' + str(len(wc.PLUGINS)).zfill(2) + ' 官方</b></div>'
                        '<div class="row"><span>引擎</span><b>v' + APP_VERSION + '</b></div>'
                        '</div>', unsafe_allow_html=True)
            st.markdown('<div class="sub" style="margin-top:10px">对话会落进事件流水。关掉浏览器，存档还在。</div>', unsafe_allow_html=True)
            if st.button("去做一张角色卡 →", use_container_width=True):
                go("chars")

    section("PLUGINS / 官方 " + str(len(wc.PLUGINS)) + " 件")
    st.markdown('<div class="sub" style="margin:-4px 0 8px">插件不是装饰。它们把人物卡、背包、地图、时线和记忆检索真正接进场景：装上一件，它就跟着存档走；关掉一件，它立刻从桌上消失。下面这些全部随引擎出厂。</div>',
                unsafe_allow_html=True)
    cols = st.columns(2)
    for i, pl in enumerate(wc.PLUGINS):
        with cols[i % len(cols)]:
            st.markdown('<div class="plrow"><div class="pl-ico">' + pl["icon"] +
                        '</div><div><b>' + esc(pl["name"]) + '</b><span>' + esc(pl["desc"]) + '</span></div></div>',
                        unsafe_allow_html=True)

# =====================================================================
# 二、世界书广场 + 单本详情
# =====================================================================
def page_worlds() -> None:
    _flash()
    section("WORLDBOOK PLAZA / 世界书")
    publish_entry("发布世界书", "worldbook")
    st.markdown('<div class="sub" style="margin-bottom:12px;color:var(--muted);font-size:.86rem">'
                '世界书只写世界观：背景、规则、地点、传说。角色卡与模组是挂在书后的另一层，不会混进书里。</div>',
                unsafe_allow_html=True)
    if not wc.WORLDS:
        st.markdown('<div class="emptybig"><div class="kicker">WORLDBOOK PLAZA / 空书架</div>'
                    '<h2>还没有人写下第一本世界书。</h2>'
                    '<p class="lead">世界书是一本世界的底稿：它讲清楚这是个什么地方、谁在这里掌权、什么规矩不能碰。'
                    '写完之后可以直接进场，也可以再为它添角色和模组。</p></div>', unsafe_allow_html=True)
        e1, e2, e3 = st.columns([1.25, 1.1, 2.4])
        with e1:
            if st.button("发布第一本世界书 →", key="worlds-empty-create", type="primary", use_container_width=True):
                go("create", kind="worldbook")
        with e2:
            if st.button("看新手教程", key="worlds-empty-tutorial", use_container_width=True):
                go("tutorial")
        with e3:
            st.markdown('<div class="sub" style="padding-top:9px">不知道写什么？教程里有一份可以直接照着填的示例。</div>', unsafe_allow_html=True)
        return
    for w in wc.WORLDS:
        cover = cover_uri(w["id"])
        c1, c2 = st.columns([1.1, 2.6])
        with c1:
            if cover:
                st.markdown('<img class="cover" style="width:100%;height:150px" src="' + cover + '" alt="">',
                            unsafe_allow_html=True)
        with c2:
            st.markdown('<div class="kicker">WORLD FILE / ' + w["id"].upper() + '</div>'
                        '<h3 style="margin:.15rem 0 .2rem">' + esc(w["name"]) + '</h3>'
                        '<div class="sub">' + esc(w["subtitle"]) + ' · ' + esc(w["era"]) + '</div>'
                        '<div class="tags">' + "".join('<span class="tag">' + esc(t) + '</span>' for t in w["tags"]) +
                        '<span class="tag">' + str(len(w["worldbook"].get("lore", []))) + ' 条传说</span>'
                        '<span class="tag">' + str(_location_count(w)) + ' 处地点</span>'
                        '<span class="tag">' + str(len(w["npcs"])) + ' 名 NPC</span>'
                        '<span class="tag">' + str(len(w.get("companions", []))) + ' 名同行</span>' +
                        ('<span class="tag" style="border-color:var(--brass);color:var(--coral2)">社区 · ' +
                         esc(w.get("author") or "无名旅人") + '</span>' if w.get("custom") else "") +
                        '</div>',
                        unsafe_allow_html=True)
            b1, b2, _ = st.columns([1.1, 1.1, 2.6])
            with b1:
                if st.button("打开世界书 →", key="plaza-" + w["id"], use_container_width=True):
                    go("world", w=w["id"])
            with b2:
                if st.button("直接进场", key="enter-" + w["id"], use_container_width=True):
                    go("scene", w=w["id"], l=w["locations"][0]["id"])
        st.markdown('<hr>', unsafe_allow_html=True)


def _accent_color(w: dict) -> str:
    c = str(w.get("accent") or "#b08a4f")
    if len(c) == 7 and c.startswith("#") and all(ch in "0123456789abcdefABCDEF" for ch in c[1:]):
        return c
    return "#b08a4f"


def page_world() -> None:
    wid = SS.w
    w = world_meta(wid)
    book = w["worldbook"]
    back("世界书广场", "worlds")
    cover = cover_uri(wid)
    img = ('<img src="' + cover + '" alt="">') if cover else ""
    _bstyle = (' style="background:linear-gradient(118deg,' + _accent_color(w) +
               ' 0%,#3a2b1f 48%,#1d1712 100%)"') if not cover else ""
    st.markdown('<div class="banner"' + _bstyle + '>' + img +
                '<div class="shade"></div><div class="meta">WORLD FILE / ' + wid.upper() + '</div>'
                '<div class="txt"><div class="kicker">' + esc(w["era"]) + '</div>'
                '<h2>' + esc(w["name"]) + '</h2>'
                '<div class="sub">' + esc(w["subtitle"]) + '</div>'
                '<div class="tags" style="margin-top:8px">' +
                "".join('<span class="tag">' + esc(t) + '</span>' for t in w["tags"]) +
                '<span class="tag">难度 ' + esc(w["difficulty"]) + '</span></div></div></div>',
                unsafe_allow_html=True)

    left, right = st.columns([2.06, 1.0])
    with left:
        _bg = str(w.get("background") or "").strip()
        _rules = book.get("rules") or []
        _map_html = _custom_map_html(w.get("map"))
        _tab_defs: list[tuple[str, str]] = []
        if _bg:
            _tab_defs.append(("background", "背景"))
        if book.get("lore"):
            _tab_defs.append(("lore", "传说"))
        if book.get("history"):
            _tab_defs.append(("history", "历史"))
        if book.get("factions"):
            _tab_defs.append(("factions", "势力"))
        _tab_defs.append(("locations", "地点"))
        if _map_html:
            _tab_defs.append(("map", "地图"))
        if _rules or w.get("ruleset") or w.get("custom"):
            _tab_defs.append(("rules", "规矩"))
        if book.get("rumors"):
            _tab_defs.append(("rumors", "传闻"))
        _tabs = st.tabs([label for _, label in _tab_defs])
        _tabmap = {tid: tab for (tid, _), tab in zip(_tab_defs, _tabs)}

        if "background" in _tabmap:
            with _tabmap["background"]:
                _paras = [x.strip() for x in _bg.splitlines() if x.strip()]
                st.markdown('<div class="book-txt">' + "".join(
                    '<p class="' + ("lead" if i == 0 else "") + '">' + esc(x) + '</p>'
                    for i, x in enumerate(_paras)) + '</div>', unsafe_allow_html=True)
        if "lore" in _tabmap:
            with _tabmap["lore"]:
                st.markdown('<div class="book-txt">' + "".join(
                    '<p class="' + ("lead" if i == 0 else "") + '">' + esc(x) + '</p>'
                    for i, x in enumerate(book.get("lore") or [])) + '</div>', unsafe_allow_html=True)
        if "history" in _tabmap:
            with _tabmap["history"]:
                st.markdown("".join(
                    '<div class="fact"><b>' + esc(h.get("when", "未记年")) + '</b><div class="why">' +
                    esc(h.get("what", "")) + '</div></div>' for h in (book.get("history") or [])),
                    unsafe_allow_html=True)
        if "factions" in _tabmap:
            with _tabmap["factions"]:
                st.markdown("".join(
                    '<div class="fact"><b>' + esc(f.get("name", "")) + '</b> <span class="chip">' +
                    esc(f.get("stance", "")) + '</span>'
                    '<div class="why">' + esc(f.get("desc", "")) + '</div></div>'
                    for f in (book.get("factions") or [])), unsafe_allow_html=True)
        with _tabmap["locations"]:
            _real_locs = wc.locations_without_placeholder(w)
            if _real_locs:
                for loc in _real_locs:
                    st.markdown('<div class="loc"><div class="nm">' + esc(loc.get("name", "")) + '</div>'
                                '<div class="ds">' + esc(loc.get("desc", "")) + '</div>'
                                '<div class="hk">钩子：' + esc(loc.get("hook", "—")) + '</div></div>',
                                unsafe_allow_html=True)
            else:
                st.markdown('<div class="empty">这本世界书还没写地点。进场以后，叙事先替你定下第一处地名。</div>',
                            unsafe_allow_html=True)
        if "map" in _tabmap:
            with _tabmap["map"]:
                st.markdown(_map_html, unsafe_allow_html=True)
        if "rules" in _tabmap:
            with _tabmap["rules"]:
                _rset = next((r for r in wc.RULESETS if r["id"] == (w.get("ruleset") or "")), None)
                if _rules:
                    st.markdown('<div class="book-txt">' + "".join(
                        '<p style="font-size:.9rem">· ' + esc(r) + '</p>' for r in _rules) + '</div>',
                        unsafe_allow_html=True)
                elif _rset:
                    st.markdown('<div class="card" style="padding:14px 16px"><div class="kicker">本世界书套用 · 规则书</div>'
                                '<div style="font-family:Georgia,serif;font-size:1.05rem;margin:4px 0 2px">' +
                                esc(_rset["name"]) + '</div><div class="sub" style="margin-top:4px">' +
                                esc(_rset.get("desc", "")) + '</div></div>', unsafe_allow_html=True)
                else:
                    st.markdown('<div class="empty">作者没有写世界规则，进场后按当前规则书判定。</div>',
                                unsafe_allow_html=True)
        if "rumors" in _tabmap:
            with _tabmap["rumors"]:
                st.markdown('<div class="book-txt">' + "".join('<p>' + esc(r) + '</p>' for r in (book.get("rumors") or [])) +
                            '</div>', unsafe_allow_html=True)

        if w.get("npcs") or w.get("companions"):
            section("CAST / 世界里的人")
        for n in w["npcs"]:
            st.markdown('<div class="cast"><div class="av" style="background:' + n["accent"] + '">' +
                        esc(n["name"][0]) + '</div><div><div class="nm">' + esc(n["name"]) +
                        '</div><div class="rl">NPC · ' + esc(n["role"]) + '</div>'
                        '<div class="bio">' + esc(n["persona"]) + '</div></div></div>',
                        unsafe_allow_html=True)
        for c in w.get("companions", []):
            st.markdown('<div class="cast"><div class="av" style="background:' + c["color"] + '">' +
                        esc(c["name"][0]) + '</div><div><div class="nm">' + esc(c["name"]) +
                        '</div><div class="rl">同行 · ' + esc(c["role"]) + '</div>'
                        '<div class="bio">' + esc(c["bio"]) + '</div></div></div>',
                        unsafe_allow_html=True)
        _custom = engine(wid)._custom_cards()
        if _custom:
            section("JOINED / 已加入这本世界")
            for cc in _custom:
                _m = next((y for y in wc.JOIN_MODES if y["id"] == wc.join_mode_of(cc)), wc.JOIN_MODES[0])
                st.markdown('<div class="cast"><div class="av" style="background:#8c7bd8">' +
                            esc(cc.get("name", "?")[0]) + '</div><div><div class="nm">' +
                            esc(cc.get("name", "")) + '</div><div class="rl">' + esc(_m["name"]) +
                            ' · ' + esc(cc.get("role", "")) + '</div>' +
                            '<div class="bio">' + esc(_m["desc"]) + '</div></div></div>',
                            unsafe_allow_html=True)

    with right:
        section("ENTER / 进场")
        st.markdown('<div class="sub" style="color:var(--muted);font-size:.82rem;margin-bottom:6px">'
                    '选一个地点开始这一回合。</div>', unsafe_allow_html=True)
        _enter_locs = wc.locations_without_placeholder(w)
        if _enter_locs:
            for loc in _enter_locs:
                if st.button("→ " + loc["name"], key="loc-" + wid + "-" + str(loc["id"]), use_container_width=True):
                    go("scene", w=wid, l=loc["id"])
        else:
            st.markdown('<div class="sub" style="color:var(--muted);font-size:.8rem;margin-bottom:6px">'
                        '地点还没写。走进去，第一回合由叙事先定下这里的地名。</div>', unsafe_allow_html=True)
            for loc in w.get("locations") or []:
                if st.button("→ 从这里开始（未名之地）", key="loc-" + wid + "-" + str(loc["id"]),
                             use_container_width=True):
                    go("scene", w=wid, l=loc["id"])
        if st.button("＋ 往世界里加一个角色", use_container_width=True):
            SS.page = "chars"
            st.rerun()

        section("RULESET / 规则")
        _cur_rid = str(w.get("ruleset") or profile().get("ruleset") or "")
        cur = next((r for r in wc.RULESETS if r["id"] == _cur_rid), wc.RULESETS[0])
        _rk = ("本世界书套用 · " if w.get("ruleset") else "当前规则书 · ")
        st.markdown('<div class="card" style="padding:12px"><div class="kicker">' + esc(_rk + cur["name"]) + '</div>'
                    '<div class="sub" style="font-size:.8rem;margin-top:4px">' + esc(cur["desc"]) + '</div></div>',
                    unsafe_allow_html=True)
        if st.button("查看规则书 →", use_container_width=True):
            go("rules")

        section("MODULES / 模组")
        mods = [m for m in wc.MODULES if m["world"] == wid]
        st.markdown('<div class="sub" style="color:var(--muted);font-size:.82rem;margin-bottom:8px">'
                    '这本世界有 ' + str(len(mods)) + ' 个已经搭好骨架的剧本。选一个，DM 会顺着三幕推。</div>',
                    unsafe_allow_html=True)
        for m in mods[:2]:
            st.markdown('<div class="fact" style="margin-bottom:6px"><b>' + esc(m["title"]) + '</b>'
                        '<div class="why">' + esc(m["pitch"]) + '</div></div>', unsafe_allow_html=True)
        if st.button("模组 · 看这本世界的剧本 →", key="world-mods-" + wid, use_container_width=True):
            go("mods", w=wid)

        section("CREATE / 在这里写一个角色")
        _jm = [x["id"] for x in wc.JOIN_MODES]
        with st.form("newcard"):
            name = st.text_input("名字", max_chars=12, key="nc-name")
            role = st.text_input("身份", value="旅人", max_chars=12, key="nc-role")
            quote = st.text_input("一句话", max_chars=40, key="nc-quote")
            jm = st.radio("这个角色由谁控制？", _jm,
                          format_func=lambda x: next(y["name"] for y in wc.JOIN_MODES if y["id"] == x),
                          horizontal=True, key="nc-join")
            st.caption(next(y["desc"] for y in wc.JOIN_MODES if y["id"] == jm))
            ok = st.form_submit_button("写进这本世界")
        if ok and name.strip():
            e = engine(wid)
            card = e.create_character({"name": name.strip(), "role": role.strip() or "旅人",
                                       "greeting": quote.strip() or "（向你点了点头）",
                                       "quote": quote.strip()}, join_mode=jm)
            SS["just_added"] = card["name"] + " · " + next(y["name"] for y in wc.JOIN_MODES if y["id"] == jm)
            st.rerun()
        if SS.get("just_added"):
            st.success("已写进世界：" + SS.pop("just_added"))




# =====================================================================
# 三、角色广场
# =====================================================================
def char_cards(items: list[dict], key_prefix: str, with_pick: bool = True) -> None:
    cols = st.columns(3)
    for i, c in enumerate(items):
        with cols[i % 3]:
            stats = "".join(
                '<div class="meter"><div class="k"><span>' + esc(k) + '</span><span>' + str(v) + '</span></div>'
                '<div class="bar"><i style="width:' + str(min(100, int(v) * 10)) + '%;background:' +
                c["color"] + '"></i></div></div>' for k, v in c["stats"].items())
            st.markdown('<div class="card" style="min-height:330px;border-top:2px solid ' + c["color"] + '">'
                        '<div class="av" style="background:' + c["color"] + ';margin-bottom:6px">' +
                        esc(c["name"][0]) + '</div>'
                        '<h3>' + esc(c["name"]) + '</h3>'
                        '<div class="sub" style="color:' + c["color"] + ';font-size:.76rem">' +
                        esc(c.get("role", "")) + ' · ' + esc(world_label(c.get("world", ""))) +
                        (' · 社区' if c.get("custom") else "") + '</div>'
                        '<p class="sub" style="margin:.4rem 0 .5rem">' + esc(c.get("line", "")) + '</p>'
                        + stats +
                        '<div class="sub" style="margin-top:6px;font-size:.75rem">' +
                        "".join('<span class="chip">' + esc(g) + '</span>' for g in c.get("gear", [])) +
                        '</div></div>', unsafe_allow_html=True)
            if with_pick:
                if st.button("选这个角色", key=key_prefix + c["id"], use_container_width=True):
                    p = profile()
                    p["character"] = c["name"]
                    if not wc.color_taken({**p, "color": ""}, c["color"]):
                        p["color"] = c["color"]
                    SS.profile = wc.save_profile(p)
                    st.rerun()


def page_chars() -> None:
    section("CHARACTER PLAZA / 角色")
    publish_entry("发布角色", "character")
    st.markdown('<div class="sub" style="color:var(--dim);font-size:.86rem;margin-bottom:10px">'
                '先选一张起手式，或者自己写一个。选中后，属性与起手装备会写进存档，对话里的名字和颜色也会跟着变。</div>', unsafe_allow_html=True)
    world_map = {w["name"]: w["id"] for w in wc.WORLDS}
    world_map["通用"] = ""
    filt = st.radio("筛选", ["全部"] + list(world_map.keys()),
                    horizontal=True, label_visibility="collapsed")
    items = wc.CHARACTERS
    if filt != "全部":
        items = [c for c in items if c.get("world", "") == world_map[filt]]
    if not items:
        st.markdown('<div class="emptybig"><div class="kicker">CHARACTER PLAZA / 等待第一位主角</div>'
                    '<h2>还没有角色卡。</h2>'
                    '<p class="lead">角色卡是一张「起手式」：名字、身份、三项属性、装备与一句话。'
                    '它可以属于某本世界，也可以通用；进场后属性会写进存档，对话气泡也会带上这张卡的颜色。</p></div>',
                    unsafe_allow_html=True)
        e1, e2, e3 = st.columns([1.25, 1.1, 2.4])
        with e1:
            if st.button("做一张角色卡 →", key="chars-empty-create", type="primary", use_container_width=True):
                go("create", kind="character")
        with e2:
            if st.button("看新手教程", key="chars-empty-tutorial", use_container_width=True):
                go("tutorial")
        with e3:
            st.markdown('<div class="sub" style="padding-top:9px">不写角色卡也能玩，直接用默认的「旅人」进场。</div>', unsafe_allow_html=True)
        return
    if SS.get("pick") not in [c["id"] for c in items]:
        SS.pick = items[0]["id"]
    lc, rc = st.columns([0.9, 1.5])
    with lc:
        section("ROSTER / 可用角色")
        for c in items:
            on = c["id"] == SS.pick
            label = c["name"] + "　" + c.get("role", "")
            if st.button(label, key="pickrow-" + c["id"],
                         type="primary" if on else "tertiary", use_container_width=True):
                SS.pick = c["id"]
                st.rerun()
    with rc:
        c = next(x for x in items if x["id"] == SS.pick)
        stats = "".join(
            '<div class="meter"><div class="k"><span>' + esc(k) + '</span><span>' + str(v) + '</span></div>'
            '<div class="bar"><i style="width:' + str(min(100, int(v) * 10)) + '%"></i></div></div>'
            for k, v in c["stats"].items())
        st.markdown(
            '<div class="card" style="padding-top:8px">'
            '<div class="kicker">CHARACTER / ' + esc(c["id"].upper()) + '</div>'
            '<div style="display:flex;gap:14px;align-items:center;margin:14px 0 6px">'
            '<div class="av" style="width:54px;height:54px;flex:0 0 54px;background:' + c["color"] + '">' +
            esc(c["name"][0]) + '</div><div><h3 style="margin:0">' + esc(c["name"]) + '</h3>'
            '<div class="sub" style="color:' + c["color"] + ';font-size:.78rem">' +
            esc(c.get("role", "")) + ' · ' + esc(world_label(c.get("world", ""))) +
            (' · 社区' if c.get("custom") else "") + '</div></div></div>'
            '<p class="book-txt" style="font-size:1.18rem!important;margin:.8rem 0">「' +
            esc(c.get("quote") or c.get("line", "")) + '」</p>' + stats +
            '<div style="margin-top:12px">' +
            "".join('<span class="chip">' + esc(g) + '</span>' for g in c.get("gear", [])) +
            '</div></div>', unsafe_allow_html=True)
        if st.button("用这个角色进入世界", key="use-pick", type="primary", use_container_width=True):
            p = profile()
            p["character"] = c["name"]
            if not wc.color_taken({**p, "color": ""}, c["color"]):
                p["color"] = c["color"]
            SS.profile = wc.save_profile(p)
            st.success("已选「" + c["name"] + "」。去世界书挑个地点进场吧。")

    section("YOUR CARD / 自建角色")
    st.markdown('<div class="sub" style="color:var(--dim);font-size:.84rem;margin-bottom:8px">'
                '先选加入方式，再写名字、身份和一句话。写进世界后，它就会按这个身份留在那里。</div>',
                unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1.0, 1.0, 1.0])
    with c1:
        wid = st.selectbox("写进哪本世界", [w["id"] for w in wc.WORLDS],
                           format_func=lambda x: wc.WORLD_INDEX[x]["name"], key="nc-world")
    with c2:
        cname = st.text_input("名字", max_chars=12, key="nc2-name")
    with c3:
        crole = st.text_input("身份", value="旅人", max_chars=12, key="nc2-role")
    cquote = st.text_input("一句话（会当作他的开场白）", max_chars=40, key="nc2-quote")
    _jm2 = [x["id"] for x in wc.JOIN_MODES]
    jm2 = st.radio("这个角色由谁控制？", _jm2,
                   format_func=lambda x: next(y["name"] for y in wc.JOIN_MODES if y["id"] == x),
                   horizontal=True, key="nc2-join")
    st.caption(next(y["desc"] for y in wc.JOIN_MODES if y["id"] == jm2))
    if st.button("写进世界书", key="nc2-submit", type="primary"):
        if cname.strip():
            engine(wid).create_character({"name": cname.strip(), "role": crole.strip() or "旅人",
                                          "greeting": cquote.strip() or "（向你点了点头）",
                                          "quote": cquote.strip()}, join_mode=jm2)
            st.success("已写进《" + wc.WORLD_INDEX[wid]["name"] + "》· " +
                       next(y["name"] for y in wc.JOIN_MODES if y["id"] == jm2))
        else:
            st.warning("先给个名字。")

    section("队伍 / 你的同行")
    st.markdown('<div class="sub" style="color:var(--dim);font-size:.84rem">'
                '每个世界两名同行。会插话，会提醒，也会在你犯傻时闭嘴——他们站你这边。</div>',
                unsafe_allow_html=True)
    for w in wc.WORLDS:
        st.markdown('<div class="kicker" style="margin-top:12px">' + esc(w["name"]) + '</div>',
                    unsafe_allow_html=True)
        for c in w.get("companions", []):
            st.markdown('<div class="cast"><div class="av" style="background:' + c["color"] + '">' +
                        esc(c["name"][0]) + '</div><div><div class="nm">' + esc(c["name"]) +
                        '</div><div class="rl">同行 · ' + esc(c["role"]) + '</div>'
                        '<div class="bio">' + esc(c["bio"]) + '</div></div></div>',
                        unsafe_allow_html=True)


# =====================================================================
# 四、规则书
# =====================================================================
def page_rules() -> None:
    section("RULESET PLAZA / 规则书")
    publish_entry("发布规则", "ruleset")
    st.markdown('<div class="sub" style="color:var(--muted);font-size:.86rem;margin-bottom:12px">'
                '规则书决定怎么判定成败。换规则不动世界，也不清存档，从下一回合起按新规则裁定。</div>',
                unsafe_allow_html=True)
    cur = profile()["ruleset"]
    for r in wc.RULESETS:
        on = (r["id"] == cur)
        st.markdown('<div class="card" style="border-left:3px solid ' +
                    ("var(--coral)" if on else "var(--brass)") + '">'
                    '<div class="kicker">' + ("当前使用 · " if on else "") + esc(r["tag"]) +
                    (' · 社区 · ' + esc(r.get("author") or "无名旅人") if r.get("custom") else "") + '</div>'
                    '<h3>' + esc(r["name"]) + '</h3>'
                    '<div class="sub">' + esc(r["desc"]) + '</div>'
                    '<div style="margin-top:8px">' + "".join(
                        '<p class="sub" style="font-size:.82rem;margin:.25rem 0">· ' + esc(b) + '</p>'
                        for b in r["bullets"]) + '</div></div>', unsafe_allow_html=True)
        if not on:
            if st.button("改用这套规则", key="rule-" + r["id"]):
                p = profile()
                p["ruleset"] = r["id"]
                SS.profile = wc.save_profile(p)
                st.rerun()
        st.write("")


# =====================================================================
# 五、模组
# =====================================================================
def page_mods() -> None:
    _wids = [w["id"] for w in wc.WORLDS]
    if not _wids:
        section("MODULES / 模组")
        st.markdown('<div class="emptybig"><div class="kicker">MODULE PLAZA / 还没有舞台</div>'
                    '<h2>模组要挂在一本世界书下。</h2>'
                    '<p class="lead">模组是一段搭好骨架的故事线：动机、三幕、钩子与报酬。先写一本世界书，'
                    '再回来给它写一个模组；进场时 DM 会顺着三幕往下推。</p></div>', unsafe_allow_html=True)
        e1, e2, _ = st.columns([1.25, 1.1, 2.4])
        with e1:
            if st.button("先写一本世界书 →", key="mods-empty-world", type="primary", use_container_width=True):
                go("create", kind="worldbook")
        with e2:
            if st.button("看新手教程", key="mods-empty-tutorial", use_container_width=True):
                go("tutorial")
        return
    wid = SS.get("w") or _wids[0]
    if wid not in wc.WORLD_INDEX:
        wid = _wids[0]
    wbook = world_meta(wid)
    back("回到《" + wbook["name"] + "》世界书", "world", w=wid)
    section("MODULES / " + wbook["name"] + " · 模组")
    publish_entry("发布模组", "module")
    if len(_wids) > 1:
        pick = st.selectbox("当前世界书", _wids, index=_wids.index(wid),
                            format_func=lambda x: wc.WORLD_INDEX[x]["name"], key="mods-world")
        if pick != wid:
            SS.w = pick
            SS.module = ""
            st.rerun()
    st.markdown('<div class="sub" style="color:var(--muted);font-size:.86rem;margin-bottom:10px">'
                '模组是依附在某本世界书下的一段故事线：动机、三幕、报酬都写好了。以它开局，DM 会顺着三幕推；'
                '你也可以改，或者中途把它放下。切换上面的世界书，就能看到那本书自己的模组。</div>',
                unsafe_allow_html=True)
    items = [m for m in wc.MODULES if m["world"] == wid]
    if not items:
        st.markdown('<div class="empty">这本世界还没有模组。你可以去「创作」页写一个，发布后会出现在这里。</div>',
                    unsafe_allow_html=True)
    for m in items:
        w = world_meta(m["world"]) if m["world"] in wc.WORLD_INDEX else wc.WORLDS[0]
        st.markdown('<div class="card" style="margin-bottom:12px">'
                    '<div style="display:flex;justify-content:space-between;gap:10px">'
                    '<div><div class="kicker">' + esc(w["name"]) + ' / ' + esc(m["level"]) +
                    (' · 社区 · ' + esc(m.get("author") or "无名旅人") if m.get("custom") else "") + '</div>'
                    '<h3>' + esc(m["title"]) + '</h3></div>'
                    '<div class="sub" style="text-align:right;font-size:.72rem;color:var(--muted)">'
                    + esc(m["players"]) + '<br>' + esc(m["length"]) + '</div></div>'
                    '<p class="sub" style="margin:.4rem 0 .5rem">' + esc(m["pitch"]) + '</p>'
                    '<div class="kicker" style="margin-top:6px">三幕</div>'
                    '<div class="sub" style="font-size:.8rem">' + " · ".join(esc(x) for x in m["scenes"]) + '</div>'
                    '<div class="kicker" style="margin-top:8px">钩子</div>'
                    '<div class="sub" style="font-size:.8rem">' + " · ".join(esc(x) for x in m["hooks"]) + '</div>'
                    '<div class="sub" style="margin-top:6px;font-size:.78rem;color:var(--muted)">报酬：' +
                    esc(m["reward"]) + '</div></div>', unsafe_allow_html=True)
        b1, b2, _ = st.columns([1.2, 1.2, 2.6])
        with b1:
            if st.button("以这个模组开局 →", key="mod-" + m["id"], use_container_width=True):
                SS.module = m["id"]
                go("scene", w=m["world"], l=wc.WORLD_INDEX[m["world"]]["locations"][0]["id"])
        with b2:
            if st.button("先看世界书", key="modw-" + m["id"], use_container_width=True):
                go("world", w=m["world"])
        st.markdown('<hr>', unsafe_allow_html=True)


# =====================================================================
# 六、插件广场
# =====================================================================
def page_plugins() -> None:
    section("PLUGIN PLAZA / 插件")
    publish_entry("发布插件", "plugin")
    st.markdown('<div class="sub" style="color:var(--muted);font-size:.86rem;margin-bottom:10px">'
                '官方插件给世界加面板；社区插件是提示词型的——只改 DM 的叙事规则，不执行代码。开关都跟存档走。</div>',
                unsafe_allow_html=True)
    if not wc.WORLDS:
        st.markdown('<div class="emptybig"><div class="kicker">PLUGIN PLAZA / 等一本书</div>'
                    '<h2>插件要装进一本世界书里才生效。</h2>'
                    '<p class="lead">先写一本世界书，再回来按开关把物品栏、地图、角色面板、世界输入、时线、动态视觉与人味语感装进那本书。'
                    '每本书的插件开关各自保存。</p></div>', unsafe_allow_html=True)
        e1, e2, _ = st.columns([1.25, 1.1, 2.4])
        with e1:
            if st.button("先写一本世界书 →", key="plugins-empty-world", type="primary", use_container_width=True):
                go("create", kind="worldbook")
        with e2:
            if st.button("看新手教程", key="plugins-empty-tutorial", use_container_width=True):
                go("tutorial")
        section("OFFICIAL PLUGINS / 随引擎出厂的 " + str(len(wc.PLUGINS)) + " 件")
        cols = st.columns(2)
        for i, pl in enumerate(wc.PLUGINS):
            with cols[i % len(cols)]:
                st.markdown('<div class="plrow"><div class="pl-ico">' + pl["icon"] +
                            '</div><div><b>' + esc(pl["name"]) + '</b><span>' + esc(pl["desc"]) + '</span></div></div>',
                            unsafe_allow_html=True)
        return
    wid = st.selectbox("当前世界", [w["id"] for w in wc.WORLDS],
                       format_func=lambda x: wc.WORLD_INDEX[x]["name"], key="pl-world")
    e = engine(wid)
    for pl in e.plugins():
        if not pl.get("official", True):
            continue
        c1, c2 = st.columns([3.0, 1.0])
        with c1:
            st.markdown('<div class="card" style="padding:12px 14px"><div class="kicker">' + pl["icon"] +
                        ' ' + esc(pl["name"]) + '</div><div class="sub" style="margin-top:4px">' +
                        esc(pl["desc"]) + '</div></div>', unsafe_allow_html=True)
        with c2:
            on = st.toggle("已启用" if pl["enabled"] else "已关闭", value=pl["enabled"],
                       key="pl-" + wid + "-" + pl["id"])
            if on != pl["enabled"]:
                e.toggle_plugin(pl["id"], on)
                st.rerun()
    section("COMMUNITY / 社区插件")
    items = cm.by_kind("plugin")
    if not items:
        st.markdown('<div class="card" style="opacity:.78"><div class="sub">还没有人发布插件。'
                    '去「创作」写一条叙事规则，就能挂进任意世界。</div></div>', unsafe_allow_html=True)
    installed = {p["id"] for p in e.plugins() if not p.get("official", True)}
    for item in items:
        data = item.get("data") or {}
        pid = data.get("id") or item["id"]
        on = pid in installed
        c1, c2 = st.columns([3.0, 1.0])
        with c1:
            st.markdown('<div class="card" style="padding:12px 14px"><div class="kicker">' +
                        esc(data.get("icon") or "🧩") + ' ' + esc(item.get("title") or data.get("name")) +
                        ' · 社区</div><div class="sub" style="margin-top:4px">' +
                        esc(data.get("desc") or "") + '</div>'
                        '<div class="sub" style="margin-top:4px;font-size:.72rem;color:var(--muted)">作者：' +
                        esc(item.get("author") or "无名旅人") + ' · 提示词型，不执行代码</div></div>',
                        unsafe_allow_html=True)
        with c2:
            if on:
                if st.button("已装 · 卸下", key="cpl-off-" + wid + "-" + pid, use_container_width=True):
                    e.uninstall_plugin(pid)
                    st.rerun()
            else:
                if st.button("装进当前世界", key="cpl-on-" + wid + "-" + pid, use_container_width=True):
                    e.install_plugin({"id": pid, "name": item.get("title"), "icon": data.get("icon"),
                                      "desc": data.get("desc"), "prompt": data.get("prompt"),
                                      "author": item.get("author")})
                    st.rerun()
    st.markdown('<div class="card" style="opacity:.72;margin-top:12px">'
                '<div class="kicker">THIRD-PARTY / 代码插件</div>'
                '<div class="sub" style="margin-top:4px">会执行代码的第三方插件还没开。现在只收提示词型，'
                '坏了也不会写坏存档。</div></div>', unsafe_allow_html=True)


# =====================================================================
# 七、创作
# =====================================================================
def _flash() -> None:
    if SS.get("_flash"):
        st.success(SS.pop("_flash"))


# ---------------------------------------------------------------------
# 世界书创作：五栏正文 + 可选地图草稿 + 审阅弹窗
# ---------------------------------------------------------------------
_ISSUE_CAT = {
    "character": "混入角色",
    "module": "混入模组",
    "ruleset": "混入规则书",
    "plugin": "混入插件",
    "contradiction": "设定冲突",
    "duplicate": "重复",
    "thin": "内容偏薄",
    "other": "其他",
}


def _wb_ruleset_ids() -> list[str]:
    return [r["id"] for r in wc.RULESETS]


def _wb_default_ruleset() -> str:
    ids = _wb_ruleset_ids()
    pref = str(profile().get("ruleset") or "")
    if pref in ids:
        return pref
    return ids[0] if ids else ""


def _wb_locations_text(rows: list[dict]) -> str:
    lines: list[str] = []
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        name = str(r.get("name") or "").strip()
        if not name:
            continue
        desc = str(r.get("desc") or "").strip()
        hook = str(r.get("hook") or "").strip()
        parts = [name]
        if desc or hook:
            parts.append(desc)
        if hook:
            parts.append(hook)
        lines.append("|".join(parts))
    return "\n".join(lines)


def _wb_mode_changed() -> None:
    """切换规则来源时，把当前栏内容存进出口态，回来时不丢。"""
    if "wb_rules_text" in SS:
        SS["_wb_saved_rules_text"] = SS.get("wb_rules_text") or ""
    if "wb_ruleset_id" in SS:
        SS["_wb_saved_ruleset_id"] = SS.get("wb_ruleset_id") or ""


def _wb_map_image_data_uri(uploaded) -> tuple[str, str]:
    """把上传的地图图片转成 data URI；只收 2 MB 以内的 PNG / JPEG / WebP。"""
    raw = uploaded.getvalue()
    if len(raw) > wa.MAX_MAP_IMAGE_BYTES:
        raise ValueError("地图图片请控制在 2 MB 以内。")
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif raw.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        mime = "image/webp"
    else:
        raise ValueError("只支持 PNG、JPEG 或 WebP 图片。")
    return "data:" + mime + ";base64," + base64.b64encode(raw).decode("ascii"), mime


def _wb_ensure_state() -> None:
    ids = _wb_ruleset_ids()
    default = _wb_default_ruleset()
    if SS.pop("_wb_reset", False):
        SS["wb_name"] = ""
        SS["wb_background"] = ""
        SS["wb_rules_mode"] = "custom"
        SS["wb_rules_text"] = ""
        SS["_wb_saved_rules_text"] = ""
        SS["wb_locations_text"] = ""
        SS["wb_legends_text"] = ""
        SS["wb_map_mode"] = "none"
        SS["wb_map_text"] = ""
        SS["wb_map_image"] = {}
        SS["wb_map_upload_nonce"] = int(SS.get("wb_map_upload_nonce") or 0) + 1
        SS["_wb_saved_ruleset_id"] = default
        SS["wb_ruleset_id"] = default
    ret = SS.pop("_wb_pending_return", None)
    if ret:
        SS["wb_name"] = ret.get("name", "")
        SS["wb_background"] = ret.get("background", "")
        SS["wb_locations_text"] = _wb_locations_text(ret.get("locations") or [])
        SS["wb_legends_text"] = "\n".join(ret.get("legends") or [])
        rules_text = "\n".join(ret.get("rules") or [])
        SS["_wb_saved_rules_text"] = rules_text
        SS["wb_rules_text"] = rules_text
        _ret_map = wa.normalize_map(ret.get("map"))
        SS["wb_map_mode"] = _ret_map.get("mode") or "none"
        SS["wb_map_text"] = _ret_map.get("text", "")
        if _ret_map.get("mode") == "image":
            SS["wb_map_image"] = {"data": _ret_map.get("image", ""),
                                  "name": _ret_map.get("filename") or "map.png"}
            SS["wb_map_upload_nonce"] = int(SS.get("wb_map_upload_nonce") or 0) + 1
        else:
            SS["wb_map_image"] = {}
        SS["_wb_organize_note"] = "已把混写的资料按对应栏位重新排好。地图保持原样。请你检查一遍，再点「我写完了」重新提交。"
    SS.setdefault("wb_name", "")
    SS.setdefault("wb_background", "")
    SS.setdefault("wb_rules_mode", "custom")
    SS.setdefault("_wb_saved_rules_text", "")
    SS.setdefault("wb_locations_text", "")
    SS.setdefault("wb_legends_text", "")
    SS.setdefault("wb_map_mode", "none")
    SS.setdefault("wb_map_text", "")
    SS.setdefault("wb_map_image", {})
    SS.setdefault("wb_map_upload_nonce", 0)
    SS.setdefault("_wb_saved_ruleset_id", default)
    if SS.get("wb_rules_mode") == "preset":
        if not SS.get("wb_ruleset_id") or SS.get("wb_ruleset_id") not in ids:
            SS["wb_ruleset_id"] = SS.get("_wb_saved_ruleset_id") or default
    elif "wb_rules_text" not in SS:
        SS["wb_rules_text"] = SS.get("_wb_saved_rules_text", "")


def worldbook_review_dialog() -> None:
    review = SS.get("wb_review") or {}
    pending = SS.get("wb_pending") or {}
    fields = review.get("fields") or {}
    issues = review.get("issues") or []

    @st.dialog("世界书审阅 / MANUSCRIPT REVIEW", width="large", dismissible=False)
    def _dlg() -> None:
        engine = "AI 通读" if review.get("engine") == "ai" else "本地规则"
        st.markdown('<div class="kicker">审阅引擎 · ' + engine + ' · 六栏已整理</div>', unsafe_allow_html=True)
        if review.get("note"):
            st.caption(str(review.get("note")))
        if review.get("changed"):
            st.info("AI 已把混写的资料拆进对应栏位，地图保持原样。点「返回更改」，整理后的内容会填回表单，再检查一遍。")
        if not issues:
            st.success("通读完了：没有发现严重的设定冲突，也没有发现混入世界书的角色、模组、规则书或插件。")
        for sev, label, cls in (("high", "严重", "rev"), ("medium", "比较严重", "rev warn")):
            group = [i for i in issues if str(i.get("severity")) == sev]
            if not group:
                continue
            st.markdown('<div class="kicker" style="margin:12px 0 4px">' + label + ' · ' +
                        str(len(group)) + ' 条</div>', unsafe_allow_html=True)
            for it in group:
                cat = _ISSUE_CAT.get(str(it.get("code") or "other"), "其他")
                st.markdown('<div class="' + cls + '"><b>' + esc(cat) + ' · ' + esc(it.get("title", "")) +
                            '</b><span class="s">' + esc(it.get("detail", "")) + '</span>'
                            '<span class="s">怎么改：' + esc(it.get("fix", "")) + '</span></div>',
                            unsafe_allow_html=True)
        with st.expander("看整理后的六栏", expanded=bool(review.get("changed"))):
            st.markdown('**名称**　' + esc(fields.get("name", "")), unsafe_allow_html=True)
            st.markdown('**背景**', unsafe_allow_html=True)
            st.markdown('<div class="book-txt" style="font-size:.85rem">' +
                        esc(fields.get("background", "")).replace("\n", "<br>") + '</div>',
                        unsafe_allow_html=True)
            rules = fields.get("rules") or []
            st.markdown('**规则**', unsafe_allow_html=True)
            if rules:
                st.markdown('<div class="book-txt" style="font-size:.85rem">' + "".join(
                    '<p style="margin:3px 0">· ' + esc(r) + '</p>' for r in rules) + '</div>', unsafe_allow_html=True)
            else:
                st.caption("规则栏留空" + ("（发布时套用所选规则书）。" if pending.get("rules_mode") == "preset" else "。"))
            locs = fields.get("locations") or []
            st.markdown('**地点**', unsafe_allow_html=True)
            if locs:
                st.markdown('<div class="book-txt" style="font-size:.85rem">' + "".join(
                    '<p style="margin:3px 0"><b>' + esc(l.get("name", "")) + '</b>　' +
                    esc(l.get("desc", "")) + ('　钩子：' + esc(l.get("hook", "")) if l.get("hook") else "") + '</p>'
                    for l in locs) + '</div>', unsafe_allow_html=True)
            else:
                st.caption("地点栏留空：进场后由叙事 AI 生成第一处地名。")
            legends = fields.get("legends") or []
            st.markdown('**传说**', unsafe_allow_html=True)
            if legends:
                st.markdown('<div class="book-txt" style="font-size:.85rem">' + "".join(
                    '<p style="margin:3px 0">· ' + esc(x) + '</p>' for x in legends) + '</div>', unsafe_allow_html=True)
            else:
                st.caption("传说栏留空。")
            _map = fields.get("map") or {}
            st.markdown('**地图**', unsafe_allow_html=True)
            if _map.get("mode") == "text":
                st.markdown('<div class="book-txt" style="font-size:.85rem">' +
                            esc(_map.get("text", "")).replace("\n", "<br>") + '</div>', unsafe_allow_html=True)
            elif _map.get("mode") == "image":
                st.markdown(_custom_map_html(_map), unsafe_allow_html=True)
            else:
                st.caption("地图栏留空（可选）。")

        st.markdown('<div style="height:6px"></div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            if st.button("返回更改", key="wb-back", use_container_width=True):
                SS["_wb_pending_return"] = fields
                SS["wb_review_open"] = False
                st.rerun()
        with c2:
            if st.button("直接发布", key="wb-publish", type="primary", use_container_width=True):
                mode = str(pending.get("rules_mode") or SS.get("wb_rules_mode") or "custom")
                rid = str(pending.get("ruleset_id") or "") if mode == "preset" else ""
                payload = wa.build_worldbook_payload(
                    fields, rules_mode=mode, ruleset_id=rid, author=str(pending.get("author") or ""),
                    review=review, seed=str(pending.get("draft_name") or fields.get("name") or ""))
                title = str(payload.get("name") or "未命名世界")
                try:
                    cm.publish("worldbook", title, str(pending.get("author") or ""), payload)
                except Exception as exc:  # noqa: BLE001
                    st.error("发布失败：" + str(exc))
                    return
                SS["wb_review_open"] = False
                SS["_wb_reset"] = True
                SS["wb_review"] = None
                SS["wb_pending"] = None
                SS["_flash"] = ("已发布《" + title + "》" +
                                ("，并加上「" + wa.FLAGGED_TAG + "」标签。" if review.get("flagged") else "。"))
                go("worlds")
        if issues:
            st.caption("带问题也可以发布：世界书会带上「" + wa.FLAGGED_TAG + "」标签，之后仍可修改或删除。")
        else:
            st.caption("发布后可在「世界书」广场看到它；模组与角色卡请另开一页发布。")

    _dlg()


_FORGE_KINDS = [("worldbook", "世界书"), ("character", "角色"), ("ruleset", "规则"), ("module", "模组")]
_FORGE_KIND_LABEL = dict(_FORGE_KINDS)


def _forge_color(name: str) -> str:
    palette = list(getattr(wc, "PALETTE", []) or [])
    if not palette:
        return "#D95A45"
    idx = sum(ord(ch) for ch in str(name or "")) % len(palette)
    return str(palette[idx].get("hex") or "#D95A45")


def _forge_apply_worldbook(fields: dict) -> None:
    fields = wa.normalize_fields(fields or {})
    if not str(fields.get("name") or "").strip():
        fields["name"] = "导入的世界"
    if not str(fields.get("background") or "").strip():
        fields["background"] = "这本书的第一页还是空白；可以先写下一句背景。"
    _wb_ensure_state()
    SS["_wb_reset"] = False
    SS.pop("_wb_pending_return", None)
    SS["wb_name"] = str(fields.get("name") or "")
    SS["wb_background"] = str(fields.get("background") or "")
    SS["wb_rules_mode"] = "custom"
    rules_text = "\n".join(str(x) for x in (fields.get("rules") or []))
    SS["_wb_saved_rules_text"] = rules_text
    SS["wb_rules_text"] = rules_text
    SS["wb_locations_text"] = _wb_locations_text(list(fields.get("locations") or []))
    SS["wb_legends_text"] = "\n".join(str(x) for x in (fields.get("legends") or []))
    map_data = wa.normalize_map(fields.get("map"))
    mode = str(map_data.get("mode") or "none")
    if mode == "text" and map_data.get("text"):
        SS["wb_map_mode"] = "text"
        SS["wb_map_text"] = str(map_data.get("text") or "")
        SS["wb_map_image"] = {}
    elif mode == "image" and map_data.get("image"):
        SS["wb_map_mode"] = "image"
        SS["wb_map_image"] = {"data": str(map_data.get("image") or ""),
                              "name": str(map_data.get("filename") or "map.png")}
        SS["wb_map_upload_nonce"] = int(SS.get("wb_map_upload_nonce") or 0) + 1
    else:
        SS["wb_map_mode"] = "none"
        SS["wb_map_text"] = ""
        SS["wb_map_image"] = {}
    SS.pop("wb_review_open", None)
    SS.pop("wb_review", None)
    SS.pop("wb_pending", None)
    SS.kind = "worldbook"


def _forge_apply_character(ch: dict) -> None:
    ch = cf.normalize_character(ch) or {"name": "", "role": "旅人", "line": "", "stats": {}, "gear": []}
    stats = ch.get("stats") or {}
    SS["kind"] = "character"
    SS["pc_name"] = str(ch.get("name") or "")
    SS["pc_role"] = str(ch.get("role") or "旅人")
    SS["pc_line"] = str(ch.get("line") or "")
    SS["pc_v1"] = int(stats.get("体质", 6))
    SS["pc_v2"] = int(stats.get("理智", 6))
    SS["pc_v3"] = int(stats.get("声望", 4))
    SS["pc_gear"] = "，".join(str(x) for x in (ch.get("gear") or []))
    SS["pc_color"] = _forge_color(SS["pc_name"])
    wid = str(SS.get("w") or "")
    SS["pc_world"] = wid if wid and wid in wc.WORLD_INDEX else ""


def _forge_apply_ruleset(rs: dict) -> None:
    rs = cf.normalize_ruleset(rs) or {"name": "", "tag": "导入", "desc": "", "bullets": []}
    SS["kind"] = "ruleset"
    SS["ru_name"] = str(rs.get("name") or "")
    SS["ru_tag"] = str(rs.get("tag") or "导入")
    SS["ru_desc"] = str(rs.get("desc") or "")
    SS["ru_bullets"] = "\n".join(str(x) for x in (rs.get("bullets") or []))


def _forge_apply_module(mod: dict) -> None:
    mod = cf.normalize_module(mod) or {"title": "", "pitch": "", "scenes": [], "hooks": [], "reward": ""}
    worlds = [w["id"] for w in wc.WORLDS]
    SS["kind"] = "module"
    SS["pm_title"] = str(mod.get("title") or "")
    SS["pm_level"] = str(mod.get("level") or "1–3 级")
    SS["pm_players"] = str(mod.get("players") or "1–4 人")
    SS["pm_length"] = str(mod.get("length") or "2 次聚会")
    SS["pm_pitch"] = str(mod.get("pitch") or "")
    SS["pm_scenes"] = "\n".join(str(x) for x in (mod.get("scenes") or []))
    SS["pm_hooks"] = "\n".join(str(x) for x in (mod.get("hooks") or []))
    SS["pm_reward"] = str(mod.get("reward") or "")
    wid = str(SS.get("w") or "")
    SS["pm_world"] = wid if wid in worlds else (worlds[0] if worlds else "")


def _forge_scene_rows_text(scenes: list) -> str:
    out: list[str] = []
    for scene in scenes or []:
        text = str(scene or "").strip()
        if not text:
            continue
        if "|" in text:
            out.append(text)
        elif "：" in text:
            out.append(text.replace("：", "|", 1))
        elif ":" in text:
            out.append(text.replace(":", "|", 1))
        else:
            out.append(text)
    return "\n".join(out)


def _forge_publish_world(fields: dict, author: str) -> tuple[dict, str]:
    fields = wa.normalize_fields(fields or {})
    if not str(fields.get("name") or "").strip() or not str(fields.get("background") or "").strip():
        raise cf.ForgeError("世界书至少要有名称和背景。")
    draft = wa.prepare_draft(fields)
    review = wa.audit_worldbook(draft, ruleset_name="", connector=_connector())
    final = wa.normalize_fields(review.get("fields") or draft, fallback=draft)
    payload = wa.build_worldbook_payload(final, rules_mode="custom", ruleset_id="",
                                         author=author, review=review)
    item = cm.publish("worldbook", final["name"] or "未命名世界", author, payload)
    wid = str((item.get("data") or {}).get("id") or item.get("id") or "")
    return item, wid


def _forge_publish_character(ch: dict, author: str, world_id: str = "") -> dict:
    ch = cf.normalize_character(ch)
    if not ch:
        raise cf.ForgeError("角色还需要一个名字。")
    data = dict(ch)
    data["world"] = world_id
    data["quote"] = str(ch.get("line") or "")
    data["color"] = _forge_color(ch["name"])
    return cm.publish("character", ch["name"], author, data)


def _forge_publish_ruleset(rs: dict, author: str) -> dict:
    rs = cf.normalize_ruleset(rs)
    if not rs:
        raise cf.ForgeError("规则书至少要有名称和一条规则。")
    return cm.publish("ruleset", rs["name"], author, rs)


def _forge_publish_module(mod: dict, author: str, world_id: str) -> dict:
    mod = cf.normalize_module(mod, world=world_id)
    if not mod:
        raise cf.ForgeError("模组还需要标题和至少一幕。")
    mod["world"] = world_id
    return cm.publish("module", mod["title"], author, mod)


def _forge_publish_all(bundle: dict, author: str) -> list[str]:
    bundle = bundle or {}
    published: list[str] = []
    wid = ""
    wb = bundle.get("worldbook") or {}
    if str(wb.get("name") or "").strip() and str(wb.get("background") or "").strip():
        item, wid = _forge_publish_world(wb, author)
        published.append("世界书《" + str(item.get("title") or wb.get("name")) + "》")
    rs = bundle.get("ruleset")
    if rs:
        item = _forge_publish_ruleset(rs, author)
        published.append("规则《" + str(item.get("title") or "") + "》")
    for ch in (bundle.get("characters") or [])[:cf.MAX_CHARACTERS]:
        item = _forge_publish_character(ch, author, wid)
        published.append("角色「" + str(item.get("title") or "") + "」")
    # 模组必须挂在已发布的世界书上；没有新世界时，用当前选中的已发布世界。
    if not wid:
        cur = str(SS.get("w") or "")
        if cur and cur in wc.WORLD_INDEX:
            wid = cur
        elif wc.WORLDS:
            wid = wc.WORLDS[0]["id"]
    mod = bundle.get("module")
    if mod and wid:
        item = _forge_publish_module(mod, author, wid)
        published.append("模组《" + str(item.get("title") or "") + "》")
    return published


def _forge_publish_single(kind: str, data: dict, author: str) -> str:
    if kind == "worldbook":
        item, _wid = _forge_publish_world(data, author)
        return "世界书《" + str(item.get("title") or "") + "》"
    if kind == "ruleset":
        item = _forge_publish_ruleset(data, author)
        return "规则《" + str(item.get("title") or "") + "》"
    if kind == "character":
        wid = str(SS.get("w") or "")
        item = _forge_publish_character(data, author, wid if wid in wc.WORLD_INDEX else "")
        return "角色「" + str(item.get("title") or "") + "」"
    if kind == "module":
        wid = str(SS.get("w") or "")
        if wid not in wc.WORLD_INDEX:
            if wc.WORLDS:
                wid = wc.WORLDS[0]["id"]
            else:
                raise cf.ForgeError("模组需要依附一本世界书；先把世界书发布出来。")
        item = _forge_publish_module(data, author, wid)
        return "模组《" + str(item.get("title") or "") + "》"
    raise cf.ForgeError("未知的发布类型。")


def _forge_preview_text(kind: str, data: dict) -> list[str]:
    data = data or {}
    if kind == "worldbook":
        fields = wa.normalize_fields(data)
        lines = ["世界书：" + (fields.get("name") or "（未命名）"),
                 "背景：" + ((fields.get("background") or "") or "（空）"),
                 "规则 " + str(len(fields.get("rules") or [])) + " 条 · 地点 " +
                 str(len(fields.get("locations") or [])) + " 处 · 传说 " +
                 str(len(fields.get("legends") or [])) + " 条" +
                 (" · 带地图" if fields.get("map") else "")]
        for loc in (fields.get("locations") or [])[:4]:
            lines.append("  · " + str(loc.get("name") or "") + "：" + str(loc.get("desc") or ""))
        return lines
    if kind == "character":
        ch = cf.normalize_character(data) or data
        stats = ch.get("stats") or {}
        lines = ["角色：" + str(ch.get("name") or "") + " · " + str(ch.get("role") or ""),
                 "一句话：" + str(ch.get("line") or "（无）")]
        if stats:
            lines.append("体质 %s · 理智 %s · 声望 %s" % (stats.get("体质", 6), stats.get("理智", 6), stats.get("声望", 4)))
        if ch.get("gear"):
            lines.append("装备：" + "、".join(str(x) for x in ch.get("gear") or []))
        return lines
    if kind == "ruleset":
        rs = cf.normalize_ruleset(data) or data
        lines = ["规则书：" + str(rs.get("name") or "") + " · " + str(rs.get("tag") or ""),
                 (str(rs.get("desc") or "") or "（无简介）")]
        for b in (rs.get("bullets") or [])[:5]:
            lines.append("  · " + str(b))
        return lines
    if kind == "module":
        mod = cf.normalize_module(data) or data
        lines = ["模组：" + str(mod.get("title") or ""), str(mod.get("pitch") or "")]
        for s in (mod.get("scenes") or [])[:4]:
            lines.append("  · " + str(s))
        if mod.get("reward"):
            lines.append("报酬：" + str(mod.get("reward")))
        return lines
    return []


def _forge_bundle_preview(bundle: dict) -> list[str]:
    bundle = bundle or {}
    wb = wa.normalize_fields(bundle.get("worldbook") or {})
    chars = bundle.get("characters") or []
    rs = bundle.get("ruleset") or {}
    mod = bundle.get("module") or {}
    lines = ["世界书：《" + (wb.get("name") or "（未命名）") + "》",
             "  " + (wb.get("background") or ""),
             "  " + "规则 %d 条 · 地点 %d 处 · 传说 %d 条%s" % (
                 len(wb.get("rules") or []), len(wb.get("locations") or []),
                 len(wb.get("legends") or []), " · 带地图" if wb.get("map") else "")]
    if chars:
        lines.append("角色：" + "、".join(str(c.get("name") or "") for c in chars))
    if rs.get("name"):
        lines.append("规则书：" + str(rs.get("name")) + " · " + str(len(rs.get("bullets") or [])) + " 条")
    if mod.get("title"):
        lines.append("模组：" + str(mod.get("title")) + " · " + str(len(mod.get("scenes") or [])) + " 幕")
    if not chars and not rs.get("name") and not mod.get("title"):
        lines.append("（只识别到世界书；也可以只发布世界书，再继续补充其余内容。）")
    return lines


def _forge_ui(current_kind: str, author: str) -> None:
    """内容工坊：导入剧本 / PDF / 模组，AI 帮写；产出一份可预览、可改、可发布的跑团包。"""
    if SS.pop("forge_clear_text", False):
        SS["forge_text"] = ""
    items = cm.load()
    with st.expander("内容工坊 · 导入剧本 / PDF / 模组，或让 AI 帮写（可选）", expanded=False):
        st.markdown('<div class="sub" style="font-size:.84rem;line-height:1.8">'
                    '把手里的团本、设定集、PDF 或自己写的一段话丢进来，夜航会拆成'
                    '「世界书 + 角色 + 规则书 + 模组」。也可以只写一句话，让 AI 起一份草稿；'
                    '没有 API Key 时走本地拆分和离线模板，一个字段都不会丢。</div>', unsafe_allow_html=True)
        tab_import, tab_ai = st.tabs(["导入跑团包", "AI 帮写"])
        with tab_import:
            _f_nonce = int(SS.get("forge_file_nonce") or 0)
            _upload = st.file_uploader("上传剧本 / 设定 / PDF / 模组（单个 ≤ 8 MB）",
                                       type=["txt", "md", "markdown", "json", "pdf"],
                                       key="forge_file_%d" % _f_nonce)
            st.caption("支持 .txt .md .markdown .json .pdf；单个文件不超过 8 MB。上传框里的 200 MB 是组件固定文案，以这里为准。")
            st.text_area("或者直接粘贴文本", height=110, key="forge_text",
                         placeholder="把世界设定、角色卡、规则书或模组三幕粘在这里……")
            if st.button("解析并预览", key="forge_parse", type="primary"):
                try:
                    if _upload is not None:
                        raw = _upload.getvalue()
                        fname = _upload.name
                    else:
                        raw = str(SS.get("forge_text") or "").encode("utf-8")
                        fname = "粘贴文本.txt"
                    if _upload is None and not str(SS.get("forge_text") or "").strip():
                        raise cf.ForgeError("先上传一个文件，或把文本粘进上面的框里。")
                    source = cf.parse_source(fname, raw)
                    SS["forge_bundle"] = source["bundle"]
                    SS["forge_source"] = source["source"]
                    SS["forge_note"] = "已按本地规则拆成跑团包（%d 字）。预览无误后可以分别填入表单，或一键发布。" % source["source"]["chars"]
                except (cf.ForgeError, ValueError) as exc:
                    SS.pop("forge_bundle", None)
                    st.error(str(exc))
            if SS.get("forge_bundle"):
                bundle = SS["forge_bundle"]
                st.info(str(SS.get("forge_note") or "已拆成跑团包，请过目。"))
                with st.container(border=True):
                    st.markdown("  \n".join(_forge_bundle_preview(bundle)))
                    if SS.get("forge_source"):
                        src = SS["forge_source"] or {}
                        st.caption("来源：" + str(src.get("filename") or "") + " · " + str(src.get("chars") or 0) + " 字")
                wb = bundle.get("worldbook") or {}
                chars = bundle.get("characters") or []
                rs = bundle.get("ruleset") or {}
                mod = bundle.get("module") or {}
                b1, b2, b3, b4 = st.columns(4)
                with b1:
                    if st.button("填入世界书", key="forge-apply-wb", use_container_width=True,
                                 disabled=not (str(wb.get("name") or "").strip() and str(wb.get("background") or "").strip())):
                        _forge_apply_worldbook(wb)
                        st.rerun()
                with b2:
                    if st.button("填入角色", key="forge-apply-char", use_container_width=True, disabled=not chars):
                        _forge_apply_character(chars[0])
                        st.rerun()
                with b3:
                    if st.button("填入规则", key="forge-apply-rule", use_container_width=True, disabled=not rs):
                        _forge_apply_ruleset(rs)
                        st.rerun()
                with b4:
                    if st.button("填入模组", key="forge-apply-mod", use_container_width=True,
                                 disabled=not (mod and wc.WORLDS)):
                        _forge_apply_module(mod)
                        st.rerun()
                st.checkbox("我确认：以下内容会发布到本机广场，可随时删除", key="forge_confirm")
                if st.button("一键发布整套跑团包", key="forge-publish-all", type="primary",
                             use_container_width=True, disabled=not bool(SS.get("forge_confirm"))):
                    try:
                        published = _forge_publish_all(bundle, author)
                        if not published:
                            raise cf.ForgeError("没有可发布的内容：世界书至少要有名称和背景。")
                        SS._flash = "已发布：" + "、".join(published) + "。"
                        SS.pop("forge_bundle", None)
                        SS.pop("forge_source", None)
                        SS.pop("forge_note", None)
                        SS["forge_clear_text"] = True
                        SS["forge_file_nonce"] = int(SS.get("forge_file_nonce") or 0) + 1
                        SS["kind"] = "worldbook"
                        go("worlds")
                    except cf.ForgeError as exc:
                        st.error(str(exc))
        with tab_ai:
            _ai_kind = st.selectbox("要生成哪一类", [k for k, _ in _FORGE_KINDS],
                                    index=[k for k, _ in _FORGE_KINDS].index(current_kind)
                                    if current_kind in _FORGE_KIND_LABEL else 0,
                                    format_func=lambda x: _FORGE_KIND_LABEL.get(x, x),
                                    key="forge_ai_kind")
            st.text_area("一句话构想（可留空，让 AI 给一份完整草稿）", height=80, key="forge_ai_idea",
                         placeholder="例如：一座退潮时才会露出第二层城区的雾港，守夜人用记忆换灯油。")
            if st.button("AI 帮我写一份草稿", key="forge_ai_go", type="primary"):
                ctx = ""
                _w = str(SS.get("w") or "")
                if _w and _w in wc.WORLD_INDEX:
                    meta = wc.WORLD_INDEX[_w] or {}
                    ctx = str(meta.get("name") or "") + "：" + str(meta.get("blurb") or meta.get("subtitle") or "")
                try:
                    res = cf.ai_assist(_ai_kind, str(SS.get("forge_ai_idea") or ""), _connector(), context=ctx)
                    SS["forge_ai_result"] = {"kind": _ai_kind, **(res or {})}
                except cf.ForgeError as exc:
                    st.error(str(exc))
            res = SS.get("forge_ai_result")
            if res and res.get("kind") in _FORGE_KIND_LABEL:
                kind = res["kind"]
                data = res.get("data") or {}
                st.info(str(res.get("note") or "草稿已生成。"))
                with st.container(border=True):
                    st.markdown("  \n".join(_forge_preview_text(kind, data)))
                c1, c2 = st.columns(2)
                with c1:
                    if st.button("填入表单再改改", key="forge_ai_apply", use_container_width=True):
                        if kind == "worldbook":
                            _forge_apply_worldbook(data)
                        elif kind == "character":
                            _forge_apply_character(data)
                        elif kind == "ruleset":
                            _forge_apply_ruleset(data)
                        else:
                            _forge_apply_module(data)
                        st.rerun()
                with c2:
                    if st.button("直接发布这一项", key="forge_ai_publish", use_container_width=True):
                        try:
                            label = _forge_publish_single(kind, data, author)
                            SS._flash = "已发布" + label + "。"
                            SS.pop("forge_ai_result", None)
                            SS.kind = kind
                            st.rerun()
                        except cf.ForgeError as exc:
                            st.error(str(exc))


def page_create() -> None:
    section("COMMUNITY STUDIO / 创作")
    st.markdown('<div class="sub" style="color:var(--muted);font-size:.86rem;margin-bottom:10px">'
                '把你写的东西挂到广场上。世界书、角色、规则、模组发布后立刻能选；插件是提示词型的，'
                '由用户装进自己的世界。所有内容只存在本机 data/community/items.json。</div>',
                unsafe_allow_html=True)
    _flash()
    author = profile()["name"]
    kinds = [("worldbook", "世界书"), ("character", "角色"), ("ruleset", "规则"),
             ("module", "模组"), ("plugin", "插件")]
    keys = [k for k, _ in kinds]
    labels = [v for _, v in kinds]
    want = SS.get("kind", "worldbook")
    idx = keys.index(want) if want in keys else 0
    picked = st.radio("发布类型", labels, index=idx, horizontal=True,
                      label_visibility="collapsed")
    kind = keys[labels.index(picked)]
    SS.kind = kind
    _kind_hints = {
        "worldbook": "世界书只写世界观：背景、规则、地点、传说，可附一张可选的地图。角色、模组、规则书与插件另开一页。",
        "character": "角色卡是玩家扮演的起手式：属性、装备与一句话。发布后出现在「角色」页，选中时会写进存档。",
        "ruleset": "规则书决定怎么判定成败（掷骰、难度、后果）。它不写世界观；世界书可以套用它。",
        "module": "模组依附一本世界书，只在那本世界里生效。写清动机、三幕、钩子与报酬，不要把世界观重写一遍。",
        "plugin": "插件只给 DM 加一段提示词，不执行代码、不改存档。装进世界后才生效。",
    }
    st.markdown('<div class="card" style="padding:9px 14px;margin:2px 0 8px"><div class="sub" style="font-size:.84rem">' +
                _kind_hints.get(kind, "") + '</div></div>', unsafe_allow_html=True)
    st.markdown('<div class="sub" style="font-size:.76rem;margin:2px 0 10px">作者：' +
                esc(author) + ' · 发布即公开在本机广场，可随时删除。</div>', unsafe_allow_html=True)

    if kind == "module" and not wc.WORLDS:
        st.markdown('<div class="emptybig"><div class="kicker">MODULE STUDIO / 先有世界，再有模组</div>'
                    '<h2>模组需要依附一本世界书。</h2>'
                    '<p class="lead">先写一本世界书，再回来给它写一段三幕故事线。'
                    '也可以先把发布类型切到「世界书」。</p></div>', unsafe_allow_html=True)
        if st.button("去写世界书 →", key="module-create-world", type="primary"):
            SS.kind = "worldbook"
            go("create")
        return

    if kind == "worldbook":
        _wb_ensure_state()
        _wb_note = SS.pop("_wb_organize_note", "")
        if _wb_note:
            st.info(_wb_note)
        st.markdown('<div class="card" style="padding:14px 18px">'
                    '<div class="kicker">一本世界书只写世界观</div>'
                    '<div class="sub" style="margin-top:5px;line-height:1.85">'
                    '世界书回答「这是个什么地方」：背景、规则、地点、传说，还可附上一张可选的地图。角色卡、模组、规则书与插件是另挂的层，'
                    '请到上面的「发布类型」切换过去写。全部写完后点「我写完了」，我会通读一遍并帮你把混写的资料拆进对应栏位（地图保持原样）。</div></div>',
                    unsafe_allow_html=True)

        st.markdown('<div class="kicker" style="margin-top:4px">01 · 世界书名称（必填）</div>', unsafe_allow_html=True)
        st.text_input("世界书名称", max_chars=wa.MAX_NAME, key="wb_name",
                      placeholder="例如：雾港纪事", label_visibility="collapsed")

        st.markdown('<div class="kicker" style="margin-top:2px">02 · 背景（必填）</div>', unsafe_allow_html=True)
        st.text_area("背景", height=220, key="wb_background",
                     placeholder="只写这个世界本身：它的时代、地貌、谁在掌权、什么值得争夺、世界如何运转……",
                     label_visibility="collapsed")
        st.caption("把地点、传说甚至规则混在背景里也可以，点「我写完了」后会由 AI 拆进对应栏；"
                   "但不要把可扮演的角色卡、模组三幕或提示词混进来。")

        st.markdown('<div class="kicker" style="margin-top:2px">03 · 规则</div>', unsafe_allow_html=True)
        _mode = st.radio("规则来源", ["custom", "preset"], horizontal=True, key="wb_rules_mode",
                         format_func=lambda x: "自己写世界规则" if x == "custom" else "套用规则书",
                         on_change=_wb_mode_changed, label_visibility="collapsed")
        if _mode == "preset":
            _ids = _wb_ruleset_ids()
            _cur_id = SS.get("wb_ruleset_id")
            _idx = _ids.index(_cur_id) if _cur_id in _ids else 0
            _rid = st.selectbox("选择规则书", _ids, index=_idx,
                                format_func=lambda x: next((r["name"] for r in wc.RULESETS if r["id"] == x), x),
                                key="wb_ruleset_id", label_visibility="collapsed")
            _rset = next((r for r in wc.RULESETS if r["id"] == _rid), None)
            if _rset:
                _bul = "".join('<p style="font-size:.8rem;margin:2px 0">· ' + esc(b) + '</p>'
                               for b in (_rset.get("bullets") or [])[:3])
                st.markdown('<div class="card" style="padding:10px 14px;margin:2px 0 4px">'
                            '<div class="sub" style="font-size:.82rem">' + esc(_rset.get("desc", "")) + '</div>' +
                            _bul + '</div>', unsafe_allow_html=True)
        else:
            st.text_area("世界规则", height=130, key="wb_rules_text",
                         placeholder="每行一条，例如：\n低魔：魔法稀有而昂贵，施法要付出记忆作代价。\n魔法等级：一至三星是街头术士，四星以上被教会登记。\n魔法观：教会视未被登记的力量为异端。",
                         label_visibility="collapsed")
        st.caption("规则只写这个世界的魔法浓度（高魔/低魔）、魔法等级、魔法观与法则，不写 d20、掷骰或先攻——那是规则书的事。可留空。")

        st.markdown('<div class="kicker" style="margin-top:2px">04 · 地点（可选）</div>', unsafe_allow_html=True)
        st.text_area("地点", height=130, key="wb_locations_text",
                     placeholder="每行一处：名称|描述|钩子\n旧码头|木桩上挂着一排生锈的灯|守夜人说，昨晚有人从水里爬上来",
                     label_visibility="collapsed")
        st.caption("也可以留空。地点留空时，进场后的第一回合会由叙事 AI 根据背景替你定下第一处地名。")

        st.markdown('<div class="kicker" style="margin-top:2px">05 · 背景传说（可选）</div>', unsafe_allow_html=True)
        st.text_area("背景传说", height=150, key="wb_legends_text",
                     placeholder="每行一条，例如：\n三百年前，雾港的灯塔第一次没有亮。\n潮水退去时，沙滩上多了一排不是人的脚印。",
                     label_visibility="collapsed")
        st.caption("历史事件、神话、民间传闻都可以；不要写可扮演的角色卡、NPC 好感度或模组三幕。")

        st.markdown('<div class="kicker" style="margin-top:2px">06 · 地图（可选）</div>', unsafe_allow_html=True)
        _map_mode = st.radio("地图形式", ["none", "text", "image"], horizontal=True, key="wb_map_mode",
                             format_func=lambda x: {"none": "不附地图", "text": "文字描述", "image": "上传图片"}[x],
                             label_visibility="collapsed")
        if _map_mode == "text":
            st.text_area("地图描述", height=130, key="wb_map_text",
                         placeholder="写地形、海岸、山脉、道路、势力范围或比例尺……",
                         label_visibility="collapsed")
            st.caption("最多约 %d 字；地图会显示在场景的「地图」面板和世界书详情里。" % wa.MAX_MAP_TEXT)
        elif _map_mode == "image":
            _up_nonce = int(SS.get("wb_map_upload_nonce") or 0)
            _upload = st.file_uploader("上传地图图片", type=["png", "jpg", "jpeg", "webp"],
                                       key="wb_map_upload_%d" % _up_nonce)
            if _upload is not None:
                try:
                    _uri, _mime = _wb_map_image_data_uri(_upload)
                except ValueError as exc:
                    SS["wb_map_image"] = {}
                    st.error(str(exc))
                else:
                    SS["wb_map_image"] = {"data": _uri, "name": _upload.name, "mime": _mime}
            _img = SS.get("wb_map_image") or {}
            if _img.get("data"):
                st.image(_img["data"], caption="作者手绘地图 · " + str(_img.get("name") or "map.png"))
                if st.button("移除已选地图", key="wb_map_remove"):
                    SS["wb_map_image"] = {}
                    SS["wb_map_upload_nonce"] = _up_nonce + 1
                    st.rerun()
            else:
                st.caption("支持 PNG / JPEG / WebP，单张不超过 2 MB；图片会内嵌进本机世界书数据。")
        else:
            st.caption("不附地图时，场景里会显示引擎按地点自动生成的地图。")

        if st.button("我写完了 →", key="wb-submit", type="primary", use_container_width=True):
            _mode = str(SS.get("wb_rules_mode") or "custom")
            _sel_rid = str(SS.get("wb_ruleset_id") or "") if _mode == "preset" else ""
            _sel_name = next((r["name"] for r in wc.RULESETS if r["id"] == _sel_rid), "") if _sel_rid else ""
            _map_value: dict = {}
            if _map_mode == "text":
                _map_value = {"mode": "text", "text": SS.get("wb_map_text", "")}
            elif _map_mode == "image":
                _img = SS.get("wb_map_image") or {}
                _map_value = {"mode": "image", "image": _img.get("data", ""),
                              "filename": _img.get("name", "")}
            _raw = {
                "name": SS.get("wb_name", ""),
                "background": SS.get("wb_background", ""),
                "rules": SS.get("wb_rules_text", "") if _mode == "custom" else [],
                "rules_mode": _mode,
                "ruleset_id": _sel_rid,
                "ruleset_name": _sel_name,
                "locations": SS.get("wb_locations_text", ""),
                "legends": SS.get("wb_legends_text", ""),
                "map": _map_value,
            }
            _draft = wa.prepare_draft(_raw)
            if _map_mode == "image" and not _draft.get("map"):
                st.warning("你选择了上传图片，但还没有选一张有效的地图图片（PNG / JPEG / WebP，≤ 2 MB）。"
                           "也可以改选「不附地图」再提交。")
            elif not _draft["name"].strip() or not _draft["background"].strip():
                st.warning("世界书名称和背景是必填的：先把这两栏写好，再交给我审阅。")
            else:
                with st.spinner("正在通读全稿：拆栏、查冲突、看有没有混进角色或模组…"):
                    _res = wa.audit_worldbook(_draft, ruleset_name=_sel_name, connector=_connector())
                SS["wb_review"] = _res
                SS["wb_pending"] = {"author": author, "rules_mode": _mode, "ruleset_id": _sel_rid,
                                    "draft_name": _draft["name"]}
                SS["wb_review_open"] = True
                st.rerun()
        if SS.get("wb_review_open") and SS.get("wb_review"):
            worldbook_review_dialog()

    elif kind == "character":
        SS.setdefault("pc_name", "")
        SS.setdefault("pc_role", "旅人")
        SS.setdefault("pc_line", "")
        SS.setdefault("pc_v1", 6)
        SS.setdefault("pc_v2", 6)
        SS.setdefault("pc_v3", 4)
        SS.setdefault("pc_gear", "")
        _palette_names = [x["name"] for x in wc.PALETTE]
        if SS.get("pc_color") not in _palette_names:
            SS["pc_color"] = _palette_names[0] if _palette_names else ""
        world_opts = [""] + [w["id"] for w in wc.WORLDS]
        if SS.get("pc_world") not in world_opts:
            SS["pc_world"] = SS.get("w") if SS.get("w") in world_opts else ""
        c1, c2 = st.columns([1.0, 1.0])
        with c1:
            name = st.text_input("名字", max_chars=12, key="pc_name")
        with c2:
            role = st.text_input("身份", max_chars=12, key="pc_role")
        wid = st.selectbox("属于哪本世界书", world_opts, index=world_opts.index(SS["pc_world"]),
                           format_func=lambda x: wc.WORLD_INDEX[x]["name"] if x else "通用",
                           key="pc_world")
        line = st.text_input("一句话（卡片上那句）", max_chars=40, placeholder="剑还在，誓言没了。", key="pc_line")
        c3, c4, c5 = st.columns(3)
        with c3:
            v1 = st.number_input("体质", 1, 10, key="pc_v1")
        with c4:
            v2 = st.number_input("理智", 1, 10, key="pc_v2")
        with c5:
            v3 = st.number_input("声望", 1, 10, key="pc_v3")
        gear = st.text_input("装备（逗号分隔）", max_chars=60, placeholder="缺口长剑, 褪色的家徽", key="pc_gear")
        color_name = st.selectbox("颜色", _palette_names, key="pc_color")
        sent = st.button("发布到角色广场", key="pub-character-send", use_container_width=True)
        if sent:
            if not name.strip():
                st.warning("先给角色一个名字。")
            else:
                color = next((x["hex"] for x in wc.PALETTE if x["name"] == color_name), "#D95A45")
                data = {"name": name.strip(), "role": role.strip() or "旅人", "world": wid,
                        "line": line.strip(), "quote": line.strip(), "color": color,
                        "stats": {"体质": int(v1), "理智": int(v2), "声望": int(v3)},
                        "gear": [x.strip() for x in gear.replace("，", ",").split(",") if x.strip()]}
                cm.publish("character", name, author, data)
                SS._flash = "已发布角色「" + name.strip() + "」。"
                st.rerun()

    elif kind == "ruleset":
        SS.setdefault("ru_name", "")
        SS.setdefault("ru_tag", "")
        SS.setdefault("ru_desc", "")
        SS.setdefault("ru_bullets", "")
        c1, c2 = st.columns([1.4, 1.0])
        with c1:
            name = st.text_input("规则名", max_chars=24, placeholder="例如：雾港低魔", key="ru_name")
        with c2:
            tag = st.text_input("一句话标签", max_chars=8, placeholder="硬核", key="ru_tag")
        desc = st.text_input("简介", max_chars=80, placeholder="一句话说清这套规则怎么判定。", key="ru_desc")
        bullets = st.text_area("条目（每行一条，至少一条）", height=150,
                               placeholder="只有火器能伤到雾里的东西。\n每次开枪，记一次「回声」。",
                               key="ru_bullets")
        sent = st.button("发布到规则书广场", key="pub-ruleset-send", use_container_width=True)
        if sent:
            rows = _lines(bullets)
            if not name.strip() or not rows:
                st.warning("规则名和至少一条规则要填。")
            else:
                cm.publish("ruleset", name, author,
                           {"name": name.strip(), "tag": tag.strip() or "社区",
                            "desc": desc.strip(), "bullets": rows})
                SS._flash = "已发布规则「" + name.strip() + "」。"
                st.rerun()

    elif kind == "module":
        _mw_ids = [w["id"] for w in wc.WORLDS]
        SS.setdefault("pm_title", "")
        SS.setdefault("pm_level", "1–3 级")
        SS.setdefault("pm_players", "1–4 人")
        SS.setdefault("pm_length", "2 次聚会")
        SS.setdefault("pm_pitch", "")
        SS.setdefault("pm_scenes", "")
        SS.setdefault("pm_hooks", "")
        SS.setdefault("pm_reward", "")
        if SS.get("pm_world") not in _mw_ids:
            SS["pm_world"] = SS.get("w") if SS.get("w") in _mw_ids else (_mw_ids[0] if _mw_ids else "")
        c1, c2 = st.columns([1.4, 1.0])
        with c1:
            title = st.text_input("模组名", max_chars=40, placeholder="例如：雾港的第七盏灯", key="pm_title")
        with c2:
            wid = st.selectbox("挂在哪本世界书", _mw_ids, index=_mw_ids.index(SS["pm_world"]),
                               format_func=lambda x: wc.WORLD_INDEX[x]["name"], key="pm_world")
        c3, c4, c5 = st.columns(3)
        with c3:
            level = st.text_input("等级", max_chars=12, key="pm_level")
        with c4:
            players = st.text_input("人数", max_chars=12, key="pm_players")
        with c5:
            length = st.text_input("时长", max_chars=12, key="pm_length")
        pitch = st.text_area("一句话梗概", height=80, placeholder="谁要什么，谁挡路，代价是什么。", key="pm_pitch")
        scenes = st.text_area("三幕（每行一幕：地点|发生什么）", height=100,
                              placeholder="旧码头|先过守夜人这一关\n灯塔|灯油只剩最后一夜\n雾里|有人先开了枪",
                              key="pm_scenes")
        hooks = st.text_area("钩子（每行一条）", height=80,
                             placeholder="守夜人请你查一桩不该发生的失踪", key="pm_hooks")
        reward = st.text_input("报酬", max_chars=80, placeholder="一盏不灭的灯，以及一个名字。", key="pm_reward")
        sent = st.button("发布到模组广场", key="pub-module-send", use_container_width=True)
        if sent:
            scene_rows = _rows(scenes, 2)
            if not title.strip() or not scene_rows:
                st.warning("模组名和至少一幕要填。")
            else:
                cm.publish("module", title, author, {
                    "title": title.strip(), "world": wid, "level": level.strip() or "1–3 级",
                    "players": players.strip() or "1–4 人", "length": length.strip() or "1 次聚会",
                    "pitch": pitch.strip(), "scenes": [r[0] + "：" + r[1] if r[1] else r[0] for r in scene_rows],
                    "hooks": _lines(hooks), "reward": reward.strip() or "一段没人记得的往事。"})
                SS._flash = "已发布模组「" + title.strip() + "」。"
                st.rerun()

    else:
        with st.form("pub-plugin"):
            c1, c2 = st.columns([1.0, 2.0])
            with c1:
                name = st.text_input("插件名", max_chars=20, placeholder="例如：天气与潮汐")
            with c2:
                icon = st.text_input("图标（一个 emoji）", max_chars=4, value="🧩")
            desc = st.text_input("简介", max_chars=80, placeholder="它给 DM 加什么规则。")
            prompt = st.text_area("提示词（会拼进 DM 的世界附加规则）", height=170,
                                  placeholder="每回合开头先写一句潮汐与风向；涨潮时，海边的门会自己打开。")
            sent = st.form_submit_button("发布到插件广场", use_container_width=True)
        if sent:
            if not name.strip() or not prompt.strip():
                st.warning("插件名和提示词要填。")
            else:
                cm.publish("plugin", name, author,
                           {"name": name.strip(), "icon": icon.strip() or "🧩",
                            "desc": desc.strip(), "prompt": prompt.strip()})
                SS._flash = "已发布插件「" + name.strip() + "」，去插件页装进一个世界。"
                st.rerun()

    _forge_ui(kind, author)

    section("MY PUBLISHED / 我发布的")
    items = cm.load()
    if not items:
        st.markdown('<div class="card" style="opacity:.78"><div class="sub">还什么都没发布。'
                    '先写一本世界书，或者一张只有一句话的角色卡。</div></div>', unsafe_allow_html=True)
    for item in reversed(items):
        data = item.get("data") or {}
        target = data.get("id") or item["id"]
        with st.expander(cm.KINDS.get(item.get("kind"), item.get("kind")) + " · " +
                         (item.get("title") or "未命名") + " · " + item.get("created", "")):
            st.markdown('<div class="sub">作者：' + esc(item.get("author") or "无名旅人") +
                        ' · ID：' + esc(item["id"]) + '</div>', unsafe_allow_html=True)
            if item.get("kind") == "plugin":
                st.markdown('<div class="sub" style="font-size:.8rem;margin-top:6px">提示词：' +
                            esc(data.get("prompt") or "") + '</div>', unsafe_allow_html=True)
            if st.button("删除这条创作", key="del-" + item["id"]):
                if item.get("kind") == "worldbook" and SS.get("w") == target:
                    SS.w = wc.WORLDS[0]["id"] if wc.WORLDS else ""
                    SS.page = "hall"
                SS.engines.pop("eng-" + target, None)
                cm.delete(item["id"])
                SS._flash = "已删除「" + (item.get("title") or "") + "」。"
                st.rerun()


# =====================================================================
# 七、我
# =====================================================================
def _export_data_bytes() -> bytes:
    """把 worlds、community/items.json 与 profile.json 打成 zip，供备份或迁移。"""
    buf = io.BytesIO()
    base = Path(wc.DATA_ROOT) / "data"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in ("profile.json", "community/items.json"):
            fp = base / rel
            if fp.exists() and fp.is_file():
                zf.write(fp, rel)
        worlds = base / "worlds"
        if worlds.exists():
            for fp in sorted(worlds.rglob("*")):
                if fp.is_file() and "__pycache__" not in fp.parts:
                    zf.write(fp, "worlds/" + fp.relative_to(worlds).as_posix())
    return buf.getvalue()


def _open_data_folder() -> None:
    target = Path(wc.DATA_ROOT) / "data"
    try:
        target.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(target))  # type: ignore[attr-defined]
        else:
            import subprocess
            subprocess.Popen(["xdg-open", str(target)])
    except Exception as exc:  # noqa: BLE001 - 打不开文件夹不影响页面
        st.warning("打不开存档文件夹：" + str(exc))


def page_me() -> None:
    section("PROFILE / 我")
    p = profile()
    c1, c2 = st.columns([1.1, 1.6])
    with c1:
        st.markdown('<div class="card" style="text-align:center;padding:22px">'
                    '<div class="av" style="background:' + p["color"] + ';width:64px;height:64px;'
                    'font-size:1.5rem;margin:0 auto 10px">' + esc(p["name"][:1]) + '</div>'
                    '<h3 style="margin:.1rem 0">' + esc(p["name"]) + '</h3>'
                    '<div class="sub">' + esc(p.get("character") or "未选角色卡") + '</div>'
                    '<div class="sub" style="margin-top:6px;font-size:.72rem">' + p["color"] + '</div></div>',
                    unsafe_allow_html=True)
    with c2:
        newname = st.text_input("显示名", value=p["name"], max_chars=12, key="me-name")
        if newname != p["name"] and newname.strip():
            p["name"] = newname.strip()
            SS.profile = wc.save_profile(p)
            st.rerun()

        st.markdown('<div class="kicker" style="margin-top:6px">名字颜色（十色任选）</div>',
                    unsafe_allow_html=True)
        cols = st.columns(5)
        for i, item in enumerate(wc.PALETTE):
            with cols[i % 5]:
                label = ("✓ " if item["hex"] == p["color"] else "") + item["name"]
                if st.button(label, key="clr-" + item["hex"], use_container_width=True):
                    p["color"] = item["hex"]
                    SS.profile = wc.save_profile(p)
                    st.rerun()
                st.markdown('<div style="height:6px;background:' + item["hex"] + ';border-radius:2px;'
                            'margin-top:2px"></div>', unsafe_allow_html=True)
        st.markdown('<div class="sub" style="font-size:.76rem;margin-top:8px;line-height:1.7">'
                    '颜色随便挑。真撞上了，NPC 和同行会自己换开，不用你让。</div>', unsafe_allow_html=True)

    section("INTERFACE / 界面")
    st.markdown('<div class="sub" style="font-size:.8rem;color:var(--muted);line-height:1.8">'
                '主题、字号与动效只影响本机界面，不改存档。高对比会关掉纸纹与毛玻璃，把文字和边框压深。</div>',
                unsafe_allow_html=True)
    ui1, ui2, ui3 = st.columns(3)
    with ui1:
        st.radio("界面主题", options=["cream", "contrast"],
                 format_func=lambda x: "奶油纸" if x == "cream" else "高对比",
                 key="ui_theme", horizontal=True, on_change=_save_ui_prefs)
    with ui2:
        st.radio("字体大小", options=["normal", "large"],
                 format_func=lambda x: "标准" if x == "normal" else "大号",
                 key="ui_font", horizontal=True, on_change=_save_ui_prefs)
    with ui3:
        st.radio("界面动效", options=["full", "reduce"],
                 format_func=lambda x: "完整" if x == "full" else "减弱",
                 key="ui_motion", horizontal=True, on_change=_save_ui_prefs)

    section("ACTIVE CHARACTER / 角色卡")
    names = [c["id"] for c in wc.CHARACTERS]
    if names:
        idx = 0
        for i, cid in enumerate(names):
            if wc.CHARACTERS[i]["name"] == p.get("character"):
                idx = i
        pick = st.selectbox("当前使用的角色卡", names, index=idx,
                            format_func=lambda x: next(c["name"] + " · " + c["role"] for c in wc.CHARACTERS if c["id"] == x),
                            key="me-char")
        if st.button("设为当前角色"):
            card = next(c for c in wc.CHARACTERS if c["id"] == pick)
            p["character"] = card["name"]
            SS.profile = wc.save_profile(p)
            st.rerun()
        st.caption("换卡只换属性、装备与身份，不会改你上面挑的名字颜色。")
    else:
        st.markdown('<div class="sub" style="font-size:.86rem;line-height:1.85;color:var(--muted)">还没有角色卡。'
                    '可以到「角色」页做一张，也可以直接以默认的「旅人」进场——属性与身份会在第一次进场景时自动建好。</div>',
                    unsafe_allow_html=True)
        if st.button("去做一张角色卡 →", key="me-empty-char"):
            go("chars")

    section("MODEL / 在线叙事（可选）")
    st.markdown('<div class="sub" style="font-size:.8rem;color:var(--dim);max-width:720px;'
                'line-height:1.8">不填也能玩：本地规则写旁白，记忆、事件照常落盘。'
                '填了 Key，会把世界书、检索到的记忆和最近对话交给模型，句子更长，也更能接住你的话。'
                'Key 只留在这台电脑的会话或用户目录；绝不进仓库。</div>', unsafe_allow_html=True)
    kc1, kc2 = st.columns([3.0, 1.0])
    with kc1:
        key = st.text_input("DeepSeek API Key", value=SS.get("api_key", ""), type="password",
                            placeholder="sk-...（不填走离线）", key="me-key",
                            label_visibility="collapsed")
    with kc2:
        st.markdown('<div class="sub" style="font-size:.76rem;padding-top:.55rem">' +
                    ("已接入 · 在线优先" if SS.get("api_key") else "离线模式") + '</div>',
                    unsafe_allow_html=True)
    SS.api_key = (key or "").strip()
    with st.expander("高级 · 接口地址与模型", expanded=False):
        bc1, bc2 = st.columns([1.6, 1.0])
        with bc1:
            base_url = st.text_input("Base URL", value=SS.get("base_url", ""),
                                     placeholder="https://api.deepseek.com/v1",
                                     key="me-base-url")
        with bc2:
            model = st.text_input("模型", value=SS.get("model", ""),
                                  placeholder="deepseek-chat", key="me-model")
        st.caption("OpenAI 兼容的 Chat Completions 接口。留空使用默认：https://api.deepseek.com/v1 与 deepseek-chat。")
    SS.base_url = (base_url or "").strip()
    SS.model = (model or "").strip()
    try:
        import local_settings as _ls
        _remember = st.checkbox("记住在这台电脑上（写入用户目录，不进仓库）",
                                value=bool(_ls.get_api_key()), key="me-remember")
        if _remember and SS.api_key:
            _ls.set_api_key(SS.api_key)
            _ls.set_base_url(SS.base_url)
            _ls.set_model(SS.model)
        elif not _remember:
            _ls.clear_api_key()
            _ls.set_base_url("")
            _ls.set_model("")
    except Exception:  # noqa: BLE001 - 设置读写失败不影响游戏
        st.caption("本机记住 Key 不可用；本次会话仍可正常在线。")

    section("RULES & DATA / 规则与存档")
    st.markdown('<div class="sub" style="color:var(--muted);font-size:.84rem">当前规则书：' +
                esc(next(r["name"] for r in wc.RULESETS if r["id"] == p["ruleset"])) +
                '。规则书可在「规则」页更换。</div>', unsafe_allow_html=True)
    rows = []
    for w in wc.WORLDS:
        e = engine(w["id"])
        msgs = e.messages()
        rows.append('<div class="item"><span>' + esc(w["name"]) + '</span><span class="q">' +
                    str(sum(1 for m in msgs if m.get("role") == "user")) + ' 回合 / ' +
                    str(len(e.memory_workbench(include_archived=False))) + ' 条记忆</span></div>')
    st.markdown('<div class="panelbox">' + "".join(rows) + '</div>', unsafe_allow_html=True)
    st.caption("存档位置：data/worlds/<世界>/；玩家档案：data/profile.json。删掉对应世界目录就是重开。")
    _d1, _d2, _ = st.columns([1.3, 1.15, 2.6])
    with _d1:
        st.download_button("导出全部存档（.zip）", data=_export_data_bytes(),
                           file_name="nightvoyage-backup.zip", mime="application/zip",
                           use_container_width=True, key="me-export")
    with _d2:
        if st.button("打开存档文件夹", key="me-open-data", use_container_width=True):
            _open_data_folder()
    st.caption("导出的 zip 含 worlds、community/items.json 与 profile.json；可用于备份，或换一台电脑继续。")


# =====================================================================
# 八、场景
# =====================================================================
QUICK = {}

# 内置世界已清空；QUICK 留给开发者放临时快捷句，正式流程全部走 quick_actions 的通用生成。


def quick_actions(wid: str, loc_id: str) -> list[str]:
    """场景里的快捷行动：优先用当前地点的打磨句，缺了就就地生成。

    旧版按世界写死，站在城门也会出现「把信压在桌上」。现在键到地点，
    社区世界从 NPC 与相邻地点生成，任何地方都有能接的起手式。
    """
    picked = QUICK.get(wid, {}).get(loc_id)
    if picked:
        return picked
    try:
        e = engine(wid)
        meta = world_meta(wid)
    except Exception:  # noqa: BLE001
        return []
    loc = next((x for x in meta["locations"] if x["id"] == loc_id), None)
    if not loc:
        return []
    npcs = e.npcs()
    out = []
    if npcs:
        out.append("问" + npcs[0]["name"] + "这里出过什么事")
    out.append("先看四周，再决定碰什么")
    others = [x for x in meta["locations"] if x["id"] != loc_id]
    if others:
        out.append("去" + others[0]["name"])
    return out[:3]

_SPK = re.compile(r"^([^：:\s]{1,10})[：:]\s*(.+)$")


def chat_html(wid: str, loc_id: str) -> str:
    e = engine(wid)
    msgs = [m for m in e.messages() if (m.get("loc") or loc_id) == loc_id]
    me = profile()
    party = party_names(wid)
    party |= {s.split("·")[0] for s in list(party)}
    speakers = known_speakers(wid)
    speakers |= {s.split("·")[0] for s in list(speakers)}
    rows = []
    for m in msgs:
        content = str(m.get("content", ""))
        if m.get("role") == "user":
            rows.append(_bubble(me["name"], me["color"], content, "right user", "你"))
            continue
        if m.get("role") == "dice" and isinstance(m.get("check"), dict):
            rows.append(_dice_card(m["check"]))
            continue
        if m.get("role") == "system":
            rows.append(_system_line(content))
            continue
        for line in content.splitlines():
            line = line.strip()
            if not line:
                continue
            mm = _SPK.match(line)
            if mm and mm.group(1) in speakers:
                who, said = mm.group(1), mm.group(2)
                side = "right" if who in party else "left"
                color = npc_color(wid, who)
                rows.append(_bubble(who, color, said, side,
                                    "同行" if side == "right" else "NPC"))
            else:
                rows.append(_dm(line))
    if not rows:
        rows.append(_dm(wc.opening_line(e, loc_id, str(SS.get("module", "")))))
    body = "".join(rows)
    css = (
        "@font-face{font-family:\"Noto Serif SC\";src:url(\"/app/static/world/fonts/noto-serif-sc-400.woff2\") format(\"woff2\");font-weight:400;font-style:normal;font-display:swap}\n"
        "@font-face{font-family:\"Noto Serif SC\";src:url(\"/app/static/world/fonts/noto-serif-sc-600.woff2\") format(\"woff2\");font-weight:600;font-style:normal;font-display:swap}\n"
        "@font-face{font-family:\"Noto Serif SC\";src:url(\"/app/static/world/fonts/noto-serif-sc-700.woff2\") format(\"woff2\");font-weight:700;font-style:normal;font-display:swap}\n"
        "@font-face{font-family:\"Cormorant Garamond\";src:url(\"/app/static/world/fonts/cormorant-garamond-400.woff2\") format(\"woff2\");font-weight:400;font-style:normal;font-display:swap}\n"
        "@font-face{font-family:\"Cormorant Garamond\";src:url(\"/app/static/world/fonts/cormorant-garamond-500.woff2\") format(\"woff2\");font-weight:500;font-style:normal;font-display:swap}\n"
        "@font-face{font-family:\"Cormorant Garamond\";src:url(\"/app/static/world/fonts/cormorant-garamond-600.woff2\") format(\"woff2\");font-weight:600;font-style:normal;font-display:swap}\n"
        "@font-face{font-family:\"Cormorant Garamond\";src:url(\"/app/static/world/fonts/cormorant-garamond-400i.woff2\") format(\"woff2\");font-weight:400;font-style:italic;font-display:swap}\n"
        "@font-face{font-family:\"Cinzel\";src:url(\"/app/static/world/fonts/cinzel-400.woff2\") format(\"woff2\");font-weight:400;font-style:normal;font-display:swap}\n"
        "@font-face{font-family:\"Cinzel\";src:url(\"/app/static/world/fonts/cinzel-600.woff2\") format(\"woff2\");font-weight:600;font-style:normal;font-display:swap}\n"
        "@font-face{font-family:\"IM Fell English\";src:url(\"/app/static/world/fonts/im-fell-english-400.woff2\") format(\"woff2\");font-weight:400;font-style:normal;font-display:swap}\n"
        "@font-face{font-family:\"IM Fell English\";src:url(\"/app/static/world/fonts/im-fell-english-400i.woff2\") format(\"woff2\");font-weight:400;font-style:italic;font-display:swap}\n"
        "html,body{margin:0;padding:0;background:transparent;color:#2E2A23;font-family:\"Noto Serif SC\",Georgia,serif;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}\n"
        "html{scrollbar-width:thin;scrollbar-color:rgba(176,138,79,.45) transparent}\n"
        "::-webkit-scrollbar{width:7px}::-webkit-scrollbar-track{background:transparent}::-webkit-scrollbar-thumb{background:rgba(176,138,79,.4);border-radius:4px}\n"
        ".wrap{padding:8px 6px 24px;display:flex;flex-direction:column;gap:15px}\n"
        ".row{display:flex;gap:11px;align-items:flex-start}\n"
        ".row.right{flex-direction:row-reverse}\n"
        ".av{width:30px;height:30px;border-radius:50%;flex:0 0 30px;display:flex;align-items:center;justify-content:center;font-weight:600;font-size:12px;color:#FFF9EF;font-family:\"Noto Serif SC\",Georgia,serif;box-shadow:0 0 0 2px #FFFDF7,0 0 0 3px rgba(176,138,79,.32),0 4px 10px rgba(70,50,25,.12)}\n"
        ".mw{max-width:74%;min-width:0}\n"
        ".who{display:flex;align-items:baseline;gap:7px;margin:1px 3px 5px;color:#8B7A60;line-height:1}\n"
        ".row.right .who{justify-content:flex-end;text-align:right;margin-right:3px}\n"
        ".who b{font-family:\"Noto Serif SC\",Georgia,serif;font-size:12.5px;font-weight:600;letter-spacing:.06em;color:#5A4B36}\n"
        ".who span{font-family:\"Cinzel\",\"Cormorant Garamond\",serif;font-size:8px;font-weight:600;letter-spacing:.22em;color:#B08A4F;text-transform:uppercase}\n"
        ".bub{padding:11px 17px 12px;line-height:2.02;font-size:15px;letter-spacing:.015em;border:1px solid rgba(176,138,79,.32);border-left:3px solid var(--accent,#B08A4F);border-radius:16px 16px 16px 4px;background:linear-gradient(160deg,rgba(255,254,249,.95),rgba(253,246,233,.9));color:#332D24;white-space:pre-wrap;font-family:\"Noto Serif SC\",\"Cormorant Garamond\",Georgia,serif;box-shadow:0 7px 18px rgba(90,68,35,.08),inset 0 1px 0 rgba(255,255,255,.85)}\n"
        ".row.right .bub{border-left:1px solid rgba(201,89,66,.4);border-right:3px solid var(--accent,#C95942);border-radius:16px 16px 4px 16px;background:linear-gradient(150deg,rgba(255,243,228,.98),rgba(249,214,191,.96));color:#392A22;box-shadow:0 7px 18px rgba(150,80,55,.11),inset 0 1px 0 rgba(255,255,255,.62)}\n"
        ".dm{align-self:center;max-width:86%;text-align:left;padding:7px 26px 9px;border:none;background:none;color:#40382C;font-family:\"IM Fell English\",\"Cormorant Garamond\",\"Noto Serif SC\",Georgia,serif;font-size:15px;line-height:2.1;white-space:pre-wrap;letter-spacing:.035em}\n"
        ".dm .h{font-family:\"Cinzel\",\"Noto Serif SC\",serif;font-size:8.5px;letter-spacing:.34em;color:#B08A4F;margin-bottom:6px;text-transform:uppercase;text-align:center}\n"
        ".dm .h::before,.dm .h::after{content:\"❦\";font-family:Georgia,serif;font-size:9px;letter-spacing:0;color:rgba(228,119,94,.68);margin:0 10px;vertical-align:1px}\n"
        ".dm .t{display:block}\n"
        ".dice-wrap{display:flex;justify-content:center;padding:2px 0 4px}\n"
        ".dice-card{display:flex;align-items:center;gap:14px;padding:9px 16px 10px;border:1px solid rgba(176,138,79,.38);border-radius:14px;background:linear-gradient(160deg,rgba(255,252,244,.96),rgba(247,236,215,.92));box-shadow:0 6px 16px rgba(90,68,35,.08),inset 0 1px 0 rgba(255,255,255,.8)}\n"
        ".dice-card.ok{border-color:rgba(90,150,120,.5)}\n"
        ".dice-card.fail{border-color:rgba(201,89,66,.5)}\n"
        ".dice-face{width:46px;height:46px;flex:0 0 46px;display:flex;align-items:center;justify-content:center;border:1px solid rgba(176,138,79,.55);border-radius:10px;background:#FFFDF7;color:#8C5A27;font-family:\"Cinzel\",\"Noto Serif SC\",serif;font-size:22px;font-weight:600;box-shadow:inset 0 0 0 3px rgba(176,138,79,.1)}\n"
        ".dice-card.ok .dice-face{color:#3E7A5C;border-color:rgba(90,150,120,.55)}\n"
        ".dice-card.fail .dice-face{color:#B3452F;border-color:rgba(201,89,66,.55)}\n"
        ".dice-body{display:flex;flex-direction:column;gap:2px}\n"
        ".dice-title{font-family:\"Cinzel\",\"Noto Serif SC\",serif;font-size:8.5px;letter-spacing:.2em;color:#B08A4F;text-transform:uppercase}\n"
        ".dice-math{font-family:\"Noto Serif SC\",Georgia,serif;font-size:12px;color:#4B3E2D}\n"
        ".dice-badge{font-family:\"Noto Serif SC\",serif;font-size:12px;font-weight:600;color:#3E7A5C}\n"
        ".dice-card.fail .dice-badge{color:#B3452F}\n"
        ".sysline{display:flex;justify-content:center}\n"
        ".sysline span{padding:5px 14px;border-radius:999px;background:rgba(201,89,66,.1);border:1px solid rgba(201,89,66,.28);color:#9A4A37;font-family:\"Noto Serif SC\",serif;font-size:11.5px;letter-spacing:.03em}\n"
        ".row.last,.dice-wrap.last,.dm.last,.sysline.last{animation:msgIn .45s cubic-bezier(.2,.8,.2,1) both}\n"
        "@keyframes msgIn{from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:translateY(0)}}\n"
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}\n"
    )
    return ('<!doctype html><html><head><meta charset="utf-8"><style>' + css +
            '</style></head><body><div class="wrap">' + body +
            '</div><script>(function(){var w=document.querySelector(".wrap");if(!w)return;'
            'var k=w.children;var last=k[k.length-1];if(!last)return;last.classList.add("last");'
            'var u=document.querySelectorAll(".row.user");var a=u.length?u[u.length-1]:null;'
            'var tail=a?(document.documentElement.scrollHeight-a.offsetTop):0;'
            'if(last.getBoundingClientRect().height>220||(a&&tail>window.innerHeight)){window.scrollTo(0,Math.max(0,(a&&tail>window.innerHeight?a:last).offsetTop-14));}'
            'else{window.scrollTo(0,document.documentElement.scrollHeight);}})();</script></body></html>')


def _bubble(name: str, color: str, text: str, side: str, tag: str) -> str:
    return ('<div class="row ' + side + '"><div class="av" style="background:' + color + '">' +
            esc(name[:1]) + '</div><div class="mw" style="--accent:' + color + '"><div class="who"><b>' +
            esc(name) + '</b><span>' + esc(tag) + '</span></div><div class="bub">' + esc(text) +
            '</div></div></div>')


def _dm(text: str) -> str:
    return ('<div class="dm"><div class="h">NARRATIVE / 旁白</div><div class="t">' +
            esc(text) + '</div></div>')


def _dice_card(check: dict) -> str:
    ok = bool(check.get("ok"))
    nat20 = bool(check.get("nat20"))
    nat1 = bool(check.get("nat1"))
    label = str(check.get("label") or (str(check.get("stat") or "") + "检定"))
    stat = str(check.get("stat") or "")
    roll = str(check.get("roll", 0))
    mod = str(check.get("mod", 0))
    total = str(check.get("total", 0))
    dc = str(check.get("dc", 10))
    mode = str(check.get("mode") or "normal")
    rolls = check.get("rolls") or []
    verdict = "成功" if ok else "失败"
    note = "掷出 20 · 顺势" if nat20 else ("掷出 1 · 逆势" if nat1 else "")
    mode_label = "优势" if mode == "advantage" else ("劣势" if mode == "disadvantage" else "")
    if mode_label and len(rolls) > 1:
        dice_show = " / ".join(str(x) for x in rolls)
        pick = "取高" if mode == "advantage" else "取低"
        math = "d20 " + dice_show + "（" + pick + "） + " + stat + " " + mod + " = " + total + " · 难度 " + dc
        title = "D20 · " + label + " · " + mode_label
    else:
        math = "d20 " + roll + " + " + stat + " " + mod + " = " + total + " · 难度 " + dc
        title = "D20 · " + label
    return ('<div class="dice-wrap"><div class="dice-card ' + ("ok" if ok else "fail") + '">'
            '<div class="dice-face">' + esc(roll) + '</div><div class="dice-body">'
            '<div class="dice-title">' + esc(title) + '</div>'
            '<div class="dice-math">' + esc(math) + '</div>'
            '<div class="dice-badge">' + verdict + ((" · " + esc(note)) if note else "") + '</div>'
            '</div></div></div>')


def _system_line(text: str) -> str:
    return '<div class="sysline"><span>' + esc(text) + '</span></div>'


def scene_banner(wid: str, loc_id: str) -> None:
    w = world_meta(wid)
    loc = next((x for x in w["locations"] if x["id"] == loc_id), w["locations"][0])
    e = engine(wid)
    msgs = e.messages()
    rnd = sum(1 for m in msgs if m.get("role") == "user") + 1
    _pov = wc.pov_of(w)
    _self = "我" if _pov == "first" else ("你" if _pov in ("second", "ttrpg") else e.protagonist_name())
    here = "、".join([n["name"] for n in w["npcs"] if n.get("name")] + [_self])
    cover = art_uri(wid + "-" + loc_id)
    img = ('<img src="' + cover + '" alt="">') if cover else ""
    _sstyle = (' style="background:linear-gradient(118deg,' + _accent_color(w) +
               ' 0%,#3a2b1f 48%,#1d1712 100%)"') if not cover else ""
    st.markdown('<div class="banner scene"' + _sstyle + '>' + img + '<div class="shade"></div>'
                '<div class="meta">LOC / ' + wid.upper() + ' · ' + loc_id.upper() + '</div>'
                '<div class="txt"><div class="kicker">' + esc(w["name"]) + '</div>'
                '<h2>' + esc(loc["name"]) + '</h2>'
                '<div class="sub">' + esc(loc["desc"]) + '</div>'
                '<div class="tags" style="margin-top:6px">'
                '<span class="tag">第 ' + str(rnd) + ' 回合</span>'
                '<span class="tag">在场：' + esc(here) + '</span>'
                '<span class="tag">SPACE ' + wid + '/' + loc_id + '</span></div></div></div>',
                unsafe_allow_html=True)


from contextlib import contextmanager as _cm


@_cm
def box(key, title, right=""):
    with st.container(border=True, key="bx-" + key):
        st.markdown('<div class="ph"><b>' + title + '</b><i>' + right + '</i></div>',
                    unsafe_allow_html=True)
        yield


def _map_color(v, default="#E9E0CC"):
    v = str(v or "")
    return v if re.match(r"^#[0-9a-fA-F]{3,8}$", v) else default


def _pale(hex_color: str, keep: float = 0.24) -> str:
    """把世界书里为深色底准备的颜色，按比例兑进纸色，得到浅底上的柔和色。"""
    c = _map_color(hex_color).lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    except ValueError:
        r, g, b = 233, 224, 204
    paper = (251, 244, 228)
    return "#%02x%02x%02x" % tuple(round(paper[i] + (v - paper[i]) * keep) for i, v in enumerate((r, g, b)))


def _custom_map_html(map_data) -> str:
    """作者附的地图：手绘图片或文字描述；没有就返回空串。"""
    m = wa.normalize_map(map_data)
    if m.get("mode") == "image":
        alt = "作者手绘地图" + ((" · " + m["filename"]) if m.get("filename") else "")
        return '<img class="wmap wmap-image" src="' + m["image"] + '" alt="' + esc(alt) + '">'
    if m.get("mode") == "text":
        return ('<div class="wmap wmap-text"><div class="k">作者的文字地图 · MAP</div>'
                '<div class="tx">' + esc(m["text"]) + '</div></div>')
    return ""


def map_svg(e: wc.WorldEngine, loc_id: str) -> str:
    data = e.map_data()
    nodes = data.get("nodes") or {}
    locs = {x["id"]: x for x in e.locations()}
    wid = re.sub(r"[^A-Za-z0-9_-]", "", str(e.meta.get("id") or "world"))[:24]
    gid = "mapg-" + wid
    out = ['<svg class="wmap" viewBox="0 0 100 60" role="img" aria-label="世界地图" preserveAspectRatio="xMidYMid meet">']
    out.append('<defs><linearGradient id="' + gid + '" x1="0" y1="0" x2="0" y2="1">'
               '<stop offset="0" stop-color="#FBF4E4"/><stop offset="1" stop-color="#EFE3CB"/>'
               '</linearGradient></defs>')
    out.append('<rect width="100" height="60" fill="url(#' + gid + ')"/>')
    for r in data.get("regions") or []:
        d = esc(r.get("d") or "")
        if not d:
            continue
        out.append('<path d="' + d + '" fill="' + _pale(r.get("fill")) + '" stroke="' +
                   _pale(r.get("stroke"), 0.58) + '" stroke-width="0.28" opacity="0.9"/>')
        if r.get("label"):
            out.append('<text x="' + esc(r.get("lx", 6)) + '" y="' + esc(r.get("ly", 9)) +
                       '" font-size="2.5" fill="#7D6E5A" letter-spacing=".22">' + esc(r["label"]) + '</text>')
    for line in data.get("lines") or []:
        out.append('<path d="' + esc(line) + '" fill="none" stroke="#B08A4F" stroke-width=".55" opacity=".35"/>')
    for a, b in data.get("links") or []:
        if a in nodes and b in nodes:
            x1, y1 = float(nodes[a][0]), float(nodes[a][1])
            x2, y2 = float(nodes[b][0]), float(nodes[b][1])
            out.append('<line x1="' + str(x1) + '" y1="' + str(y1) + '" x2="' + str(x2) + '" y2="' + str(y2) +
                       '" stroke="#C95942" stroke-width=".38" stroke-dasharray="1.5 1.3" opacity=".65"/>')
    for i, (nid, xy) in enumerate(nodes.items()):
        loc = locs.get(nid) or {}
        label = loc.get("name") or nid
        x, y = float(xy[0]), float(xy[1])
        cur = nid == loc_id
        out.append('<circle cx="' + str(x) + '" cy="' + str(y) + '" r="' + ("2.1" if cur else "1.45") +
                   '" fill="' + ("#E4775E" if cur else "#B08A4F") + '" stroke="#FFFDF7" stroke-width=".35"/>')
        if cur:
            out.append('<circle cx="' + str(x) + '" cy="' + str(y) +
                       '" r="3.3" fill="none" stroke="#E4775E" stroke-width=".45" opacity=".85"/>')
        anchor = "end" if x > 78 else "start"
        lx = x - 2.2 if x > 78 else x + 2.2
        ly = y + (1.5 if i % 2 == 0 else -1.2)
        out.append('<text x="' + str(round(lx, 2)) + '" y="' + str(round(ly, 2)) + '" text-anchor="' + anchor +
                   '" font-size="2.25" fill="' + ("#C95942" if cur else "#4A4134") + '">' + esc(label) + '</text>')
    out.append('<g opacity=".85"><path d="M92,13 L90.5,18 L92,17 L93.5,18 Z" fill="#C95942"/>'
               '<text x="92" y="10.5" font-size="2.1" text-anchor="middle" fill="#C95942">N</text></g>')
    out.append('<text x="4" y="58" class="cap">' + esc(data.get("caption") or "") + '</text>')
    out.append('</svg>')
    return "".join(out)


def map_view(e: wc.WorldEngine, loc_id: str) -> str:
    """场景里的地图：作者附了地图就用作者的，否则用引擎生成的地点图。"""
    data = e.map_data()
    return _custom_map_html(data) or map_svg(e, loc_id)


def map_panel(e: wc.WorldEngine, loc_id: str) -> None:
    if not e.plugin_enabled("map"):
        return
    data = e.map_data()
    here = next((x["name"] for x in e.locations() if x["id"] == loc_id), "")
    with st.expander("地图 / WORLD MAP · " + here, expanded=False):
        c1, c2 = st.columns([3.1, 1.0], gap="medium")
        with c1:
            st.markdown(map_view(e, loc_id), unsafe_allow_html=True)
            if data.get("generated"):
                st.caption("这张图是引擎按地点自动生成的；在世界书里附上地图后就会换成作者地图。")
            elif data.get("source") == "image":
                st.caption("作者手绘地图 · 来自世界书")
        with c2:
            st.markdown('<div class="kicker" style="margin-bottom:6px">移动 / TRAVEL</div>',
                        unsafe_allow_html=True)
            for loc in e.locations():
                active = loc["id"] == loc_id
                if st.button(("● " if active else "→ ") + loc["name"], key="mapgo-" +
                             str(e.meta.get("id")) + "-" + loc["id"], use_container_width=True):
                    go("scene", w=e.meta["id"], l=loc["id"])
            if data.get("generated"):
                st.caption("AI 自动制图")


def party_bar(e: wc.WorldEngine, p: dict) -> None:
    chips = ['<span class="pchip me"><i style="background:' + p["color"] + '">' +
             esc(p["name"][:1]) + '</i>' + esc(p["name"]) + '<em>你</em></span>']
    party = e.party()
    for c in party:
        chips.append('<span class="pchip"><i style="background:' + c["color"] + '">' +
                     esc(c["name"][:1]) + '</i>' + esc(c["name"]) + '<em>' + esc(c["role"]) +
                     '</em></span>')
    if not party:
        chips.append('<span class="pempty">独行——这一场没有同行跟着</span>')
    st.markdown('<div class="partybar"><span class="lbl">队伍 / PARTY</span>' + "".join(chips) +
                '</div>', unsafe_allow_html=True)


def review_dialog(issues: list[dict]) -> None:
    @st.dialog("入场检查 / ENTRY REVIEW")
    def _dlg() -> None:
        warn = sum(1 for i in issues if i["level"] == "warn")
        st.markdown('<div class="sub" style="font-size:.82rem;line-height:1.8">本地规则先过一遍：'
                    '' + str(len(issues)) + ' 条要留意（' + str(warn) + ' 条建议改）。<b>不拦你进场</b>，随时能改。</div>', unsafe_allow_html=True)
        st.markdown("".join(
            '<div class="rev ' + ("warn" if i["level"] == "warn" else "") + '"><b>' +
            esc(i["title"]) + '</b><span class="s">' + esc(i["detail"]) + '</span></div>'
            for i in issues), unsafe_allow_html=True)
        st.caption("进场景后，在「详情」的「角色」页也能随时重查一次。")
        if st.button("知道了，进去", type="primary", use_container_width=True):
            st.rerun()
    _dlg()


def scene_map_popover(e: wc.WorldEngine, loc_id: str) -> None:
    data = e.map_data()
    with st.popover("地图 / MAP", use_container_width=True):
        st.markdown(map_view(e, loc_id), unsafe_allow_html=True)
        if data.get("generated"):
            st.caption("AI 自动制图 · 可按地点移动")
        st.markdown('<div class="kicker" style="margin:8px 0 6px">移动 / TRAVEL</div>', unsafe_allow_html=True)
        cols = st.columns(2)
        for i, loc in enumerate(e.locations()):
            with cols[i % 2]:
                active = loc["id"] == loc_id
                if st.button(("● " if active else "→ ") + loc["name"], key="mg-" +
                             str(e.meta.get("id")) + "-" + loc["id"], use_container_width=True):
                    go("scene", w=e.meta["id"], l=loc["id"])


def scene_roster(e: wc.WorldEngine, p: dict, sheet: dict, w: dict, loc_id: str = "") -> None:
    with box("char", "角色", p.get("character") or "玩家"):
        st.markdown('<div style="display:flex;gap:9px;align-items:center;margin-bottom:10px">'
                    '<div class="av" style="background:' + p["color"] + ';width:36px;height:36px;flex:0 0 36px">' +
                    esc(p["name"][:1]) + '</div><div>'
                    '<div style="font-family:Georgia,serif;font-size:1rem;color:var(--ink)">' +
                    esc(p["name"]) + '</div>'
                    '<div style="font-size:.66rem;color:var(--faint)">' + esc(w["name"]) +
                    ' / 现场</div></div></div>', unsafe_allow_html=True)
        for k, v in sheet.items():
            st.markdown('<div class="meter"><div class="k"><span>' + esc(k) + '</span><span>' +
                        str(v) + ' / 10</span></div><div class="bar"><i style="width:' +
                        str(min(100, int(v) * 10)) + '%"></i></div></div>', unsafe_allow_html=True)
        if e.player_state().get("downed"):
            st.markdown('<div class="empty" style="border-color:rgba(201,89,66,.4);color:#9A4A37">体质归零：你倒下了。先休整，再继续。</div>', unsafe_allow_html=True)
    uc = st.columns(3)
    for col, k in zip(uc, list(sheet.keys())[:3]):
        with col:
            if st.button(k[:1] + "↑", key="up-" + k, help="把「" + k + "」加 1", use_container_width=True):
                e.patch_sheet(k, 1)
                st.rerun()
    if e.player_state().get("downed"):
        if st.button("休整 · 体质 +3 / 理智 +1", key="rest-" + str(w.get("id")), use_container_width=True):
            e.rest(loc_id)
            st.rerun()
    comps = e.party()
    with box("party", "队伍", "同行" if comps else "独行"):
        if comps:
            for c in comps:
                st.markdown('<div style="display:flex;gap:8px;align-items:center;margin-bottom:7px">'
                            '<div class="av" style="background:' + c["color"] + ';width:26px;height:26px;'
                            'font-size:.7rem">' + esc(c["name"][0]) + '</div>'
                            '<div><div style="font-size:.8rem;color:var(--ink)">' + esc(c["name"]) +
                            '</div><div style="font-size:.64rem;color:var(--faint)">' + esc(c["role"]) +
                            '</div></div></div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="empty">目前独行。可在「详情」里招募同行。</div>', unsafe_allow_html=True)
    players = e.players()
    if players:
        with box("players", "其他玩家", str(len(players)) + " 人"):
            for c in players:
                st.markdown('<div style="display:flex;gap:8px;align-items:center;margin-bottom:7px">'
                            '<div class="av" style="background:#8c7bd8;width:26px;height:26px;'
                            'font-size:.7rem">' + esc(c["name"][0]) + '</div>'
                            '<div><div style="font-size:.8rem;color:var(--ink)">' + esc(c["name"]) +
                            '</div><div style="font-size:.64rem;color:var(--faint)">玩家角色 · 真人控制</div>'
                            '</div></div>', unsafe_allow_html=True)


def _scene_names(e: wc.WorldEngine, p: dict) -> dict:
    names = {wc.ME: p.get("name") or "你"}
    for c in e.npcs() + e.companions() + e.players():
        names[c["id"]] = c["name"]
    return names


def _scene_timeline_html(e: wc.WorldEngine, p: dict, loc_id: str, limit: int = 14) -> str:
    """当前地点最近的事件，新的在上。"""
    evs = [ev for ev in e.world.events.all()
           if str(ev.payload.get("loc") or "") in ("", loc_id)]
    names = _scene_names(e, p)
    acts = {"MOVE": "移动", "ATTACK": "攻击", "TALK": "交谈", "INTERACT": "行动"}
    rows = []
    for ev in reversed(evs[-limit:]):
        who = names.get(ev.actor_id, ev.actor_id)
        tgt = names.get(ev.target_id, ev.target_id or "")
        act = acts.get(getattr(ev.action_type, "value", str(ev.action_type)), str(ev.action_type))
        head = "<b>T" + str(ev.tick) + "</b><span>" + esc(act) + "</span><span>" + esc(who)
        if tgt:
            head += " → " + esc(tgt)
        head += "</span>"
        text = str(ev.payload.get("text") or "").strip().replace("\n", " ")
        if len(text) > 90:
            text = text[:90] + "…"
        body = '<div class="tl-text">' + esc(text) + '</div>' if text else ""
        rows.append('<div class="tl-item"><div class="tl-top">' + head + '</div>' + body + '</div>')
    return "".join(rows)


def _scene_memory_panel(e: wc.WorldEngine, w: dict, loc_id: str) -> None:
    rows = e.recall(loc_id, limit=30)
    loc_names = {x["id"]: x["name"] for x in w.get("locations", [])}
    st.markdown('<div class="scene-panel-head"><div class="kicker">MEMORY TREE / 记忆树</div>'
                '<div class="sub">共 ' + str(len(rows)) + ' 条 · 当前地点与下属空间</div></div>',
                unsafe_allow_html=True)
    if not rows:
        st.markdown('<div class="empty">这里还没有记忆。对话、移动与判定会逐回合沉淀进来；'
                    '随着地点与关系增多，记忆树会自己长出枝丫。</div>', unsafe_allow_html=True)
    cards = []
    for idx, r in enumerate(rows, start=1):
        node = None
        try:
            node = e.world.memory.get(r["id"])
        except KeyError:
            node = None
        tick = getattr(node, "tick", "?")
        space = str(getattr(node, "space_id", "") or "")
        loc_part = space.rsplit("/", 1)[-1] if space else ""
        loc_name = loc_names.get(loc_part, "世界")
        kind = str(getattr(node, "relation_kind", "") or "memory")
        try:
            score = float(r.get("score", 0) or 0)
        except (TypeError, ValueError):
            score = 0.0
        try:
            weight = float(r.get("weight", 0) or 0)
        except (TypeError, ValueError):
            weight = 0.0
        pct = max(0, min(100, int(round(score * 100))))
        weight_text = "%.0f" % weight if abs(weight - round(weight)) < 0.05 else "%.1f" % weight
        cards.append(
            '<div class="mem-card"><div class="mem-rank">' + str(idx).zfill(2) + '</div>'
            '<div class="mem-body"><div class="mem-top"><b>' + "%.3f" % score + '</b>'
            '<span class="mem-pill">关系权重 ' + weight_text + '</span>'
            '<span class="mem-pill">T' + esc(str(tick)) + '</span>'
            '<span class="mem-pill">' + esc(kind) + '</span>'
            '<span class="mem-loc">' + esc(loc_name) + '</span></div>'
            '<div class="mem-sum">' + esc(r.get("summary", "")) + '</div>'
            '<div class="mem-bar"><i style="width:' + str(pct) + '%"></i></div>'
            '</div></div>')
    st.markdown("".join(cards), unsafe_allow_html=True)
    if rows:
        st.caption("综合分 = 关系权重 45% + 时近 30% + 重要度 25%，再乘显著度并按因果深度折减。"
                   "久未被召回的记忆会变轻；关系越重，相关的事越容易被想起来。")
    _scene_memory_workbench(e, w, loc_id)


def _scene_memory_workbench(e: wc.WorldEngine, w: dict, loc_id: str) -> None:
    """记忆工作台：编辑正文、固定（不衰减）、归档（默认不检索、可恢复）。"""
    loc_names = {x["id"]: x["name"] for x in w.get("locations", [])}
    all_rows = e.memory_workbench(include_archived=True)
    active = [r for r in all_rows if not r["archived"]]
    archived = [r for r in all_rows if r["archived"]]
    st.markdown(
        '<div class="mem-wb-head"><div class="kicker">MEMORY WORKBENCH / 记忆工作台</div>'
        '<div class="sub">共 ' + str(len(active)) + ' 条 · 已归档 ' + str(len(archived)) + ' 条</div></div>',
        unsafe_allow_html=True)
    st.caption("固定：不随时间衰减，也不被权重与分数门槛滤掉；归档：默认不进入检索与上下文，可随时恢复。"
               "改写只动这条记忆的正文，不改事件流水。")
    show_archived = st.checkbox("显示已归档的记忆", value=False,
                                key="mem-wb-show-archived-" + e.world_id)
    rows = all_rows if show_archived else active
    if not rows:
        st.markdown('<div class="empty">没有可显示的记录；勾上「显示已归档」可以找回旧记忆。</div>',
                    unsafe_allow_html=True)
        return
    if len(rows) > 30:
        st.caption("先列出前 30 条；固定项优先，其余按回合倒序。")
        rows = rows[:30]
    for r in rows:
        mid = r["id"]
        loc_name = loc_names.get(r["loc"], "世界") if r["loc"] else "世界"
        flag = "固定 · " if r["pinned"] else ""
        flag += "已归档 · " if r["archived"] else ""
        title = flag + "T" + str(r["tick"]) + " · " + loc_name + " · " + r["kind"]
        with st.expander(title, expanded=False):
            st.markdown('<div class="mem-wb-sum">' + esc(r["summary"]) + '</div>', unsafe_allow_html=True)
            st.markdown('<div class="mem-wb-meta">#' + esc(mid) + ' · 重要度 ' + str(r["importance"]) +
                        ' · 显著度 ' + str(r["prominence"]) + ' · 空间 ' + esc(r["space"]) + '</div>',
                        unsafe_allow_html=True)
            b1, b2, b3 = st.columns([1, 1, 2])
            with b1:
                if st.button("取消固定" if r["pinned"] else "固定", key="mem-pin-" + mid,
                             use_container_width=True):
                    e.pin_memory(mid, not r["pinned"])
                    st.rerun()
            with b2:
                if st.button("恢复" if r["archived"] else "归档", key="mem-arch-" + mid,
                             use_container_width=True):
                    e.archive_memory(mid, not r["archived"])
                    st.rerun()
            with b3:
                st.caption("固定优先；归档不出现在默认检索里。")
            with st.form("mem-edit-" + mid):
                new_text = st.text_area("改写这条记忆的正文", value=r["summary"], max_chars=400,
                                        key="mem-text-" + mid, label_visibility="collapsed")
                saved = st.form_submit_button("保存修改", use_container_width=True)
            if saved:
                try:
                    e.edit_memory(mid, summary=new_text)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.rerun()


def _scene_timeline_panel(e: wc.WorldEngine, p: dict, loc_id: str) -> None:
    st.markdown('<div class="scene-panel-head"><div class="kicker">TIMELINE / 时线</div>'
                '<div class="sub">当前地点 · 最近 14 条</div></div>', unsafe_allow_html=True)
    html = _scene_timeline_html(e, p, loc_id)
    if html:
        st.markdown(html, unsafe_allow_html=True)
    else:
        st.markdown('<div class="empty">还没有记录。你说的话、发生的事会按回合落在这里。</div>',
                    unsafe_allow_html=True)
    st.caption("每一次移动、交谈、攻击与判定都写进事件流水，带 before / after；回放不改历史。")


def _scene_inventory_panel(e: wc.WorldEngine) -> None:
    st.markdown('<div class="scene-panel-head"><div class="kicker">INVENTORY / 物品栏</div>'
                '<div class="sub">跨地点保留</div></div>', unsafe_allow_html=True)
    items = e.inventory()
    if items:
        rows = []
        for it in items:
            rows.append('<div class="inv-row"><b>' + esc(it["name"]) + '</b><span class="q">×' +
                        str(it.get("qty", 1)) + '</span></div>')
        st.markdown("".join(rows), unsafe_allow_html=True)
    else:
        st.markdown('<div class="empty">还空着。捡到东西会记在这。</div>', unsafe_allow_html=True)
    with st.form("pick-main", clear_on_submit=True):
        c1, c2 = st.columns([4, 1])
        with c1:
            nm = st.text_input("物品", placeholder="比如：半封信", label_visibility="collapsed",
                               key="inv-nm-main")
        with c2:
            added = st.form_submit_button("收进背包", use_container_width=True)
    if added and nm.strip():
        e.add_item(nm.strip())
        st.rerun()


def _scene_module_panel(wid: str, w: dict, mod_id: str) -> None:
    mods = [m for m in wc.MODULES if m.get("world") == wid]
    active = next((m for m in mods if m.get("id") == mod_id), None)
    st.markdown('<div class="scene-panel-head"><div class="kicker">MODULES / 模组</div><div class="sub">'
                + ("当前已启用" if active else ("本世界 " + str(len(mods)) + " 个可用" if mods else "尚未写模组"))
                + '</div></div>', unsafe_allow_html=True)
    if active:
        scenes = list(active.get("scenes") or [])
        hooks = list(active.get("hooks") or [])
        meta = " · ".join(x for x in [active.get("level", ""), active.get("players", ""),
                                      active.get("length", "")] if x)
        acts = "".join('<div class="act-row"><b>第 ' + str(i) + ' 幕</b><span>' + esc(s) +
                       '</span></div>' for i, s in enumerate(scenes, start=1))
        hook_html = ('<div class="mod-sub">HOOKS / 钩子</div><ul class="hook-list">' +
                     "".join('<li>' + esc(h) + '</li>' for h in hooks) + '</ul>') if hooks else ""
        reward = ('<div class="reward-line"><b>报酬：</b>' + esc(active.get("reward", "")) + '</div>') \
            if active.get("reward") else ""
        st.markdown('<div class="mod-panel"><div class="kicker">ACTIVE MODULE / 当前模组</div>'
                    '<h3>《' + esc(active.get("title", "")) + '》</h3>'
                    '<div class="mod-meta">' + esc(meta) + '</div>'
                    '<div class="mod-pitch">' + esc(active.get("pitch", "")) + '</div>' +
                    acts + hook_html + reward + '</div>', unsafe_allow_html=True)
        st.caption("模组只把三幕、钩子与报酬交给叙事参考，不替玩家做决定；你可以随时放下它。")
        if st.button("放下这个模组", key="sc-mod-drop-" + str(active.get("id")), use_container_width=True):
            SS.module = ""
            st.rerun()
        if len(mods) > 1:
            st.markdown('<div class="mod-sub">换一个模组</div>', unsafe_allow_html=True)
    elif not mods:
        st.markdown('<div class="empty">这个世界的模组栏还空着。模组是一段搭好骨架的戏：'
                    '动机、三幕、钩子与报酬；写好后就能在这里开局。</div>', unsafe_allow_html=True)
        if st.button("去模组页写一个 →", key="sc-mod-new", use_container_width=True):
            go("mods", w=wid)
        return
    else:
        st.markdown('<div class="sub" style="margin-bottom:8px">挑一个模组开局；进了模组之后，'
                    '旁白会顺着三幕推，但不会替你决定。</div>', unsafe_allow_html=True)
    for m in mods:
        if active and m.get("id") == active.get("id"):
            continue
        meta = " · ".join(x for x in [m.get("level", ""), m.get("players", ""),
                                      m.get("length", "")] if x)
        st.markdown('<div class="mcard"><div class="mcard-top"><b>' + esc(m.get("title", "")) +
                    '</b><span>' + esc(meta) + '</span></div><div class="mcard-sum">' +
                    esc(m.get("pitch", "")) + '</div></div>', unsafe_allow_html=True)
        if st.button("以这个模组开局", key="sc-mod-start-" + str(m.get("id")), use_container_width=True):
            SS.module = str(m.get("id"))
            st.rerun()


def scene_detail_popover(wid: str, loc_id: str, e: wc.WorldEngine, p: dict,
                         sheet: dict, mod_id: str) -> None:
    with st.popover("详情", use_container_width=True):
        st.caption("角色与入场检查、插件开关、重开都在这里；记忆、时线、物品与模组在右侧主栏。")
        tabs = st.tabs(["角色", "插件", "重开"])
        with tabs[0]:
            st.markdown('<div class="kicker">SHEET</div>', unsafe_allow_html=True)
            for k, v in sheet.items():
                st.markdown('<div class="meter"><div class="k"><span>' + esc(k) + '</span><span>' +
                            str(v) + ' / 10</span></div><div class="bar"><i style="width:' +
                            str(min(100, int(v) * 10)) + '%"></i></div></div>', unsafe_allow_html=True)
            b1, b2, b3 = st.columns(3)
            for col, k in zip((b1, b2, b3), list(sheet.keys())[:3]):
                with col:
                    if st.button(k[:1] + "↑", key="upd-" + wid + "-" + k, help="把「" + k + "」加 1", use_container_width=True):
                        e.patch_sheet(k, 1)
                        st.rerun()
            live = e.review_entry(loc_id, mod_id, p)
            st.markdown('<div class="kicker" style="margin-top:12px">REVIEW / 入场检查</div>', unsafe_allow_html=True)
            if live:
                st.markdown("".join(
                    '<div class="rev ' + ("warn" if i["level"] == "warn" else "") + '"><b>' +
                    esc(i["title"]) + '</b><span class="s">' + esc(i["detail"]) + '</span></div>'
                    for i in live), unsafe_allow_html=True)
            else:
                st.markdown('<div class="empty">配置对得上，没发现冲突。</div>', unsafe_allow_html=True)
            if st.button("重新检查", key="recheck-" + wid, use_container_width=True):
                SS.review_ack = ""
                st.rerun()
            with st.expander("队伍 · 招募 / 换人", expanded=False):
                allc = e.companions()
                labels = {c["id"]: c["name"] + " · " + c["role"] for c in allc}
                cur = e.party_ids()
                picked = st.multiselect("同行（最多两位）", list(labels.keys()), default=cur,
                                        format_func=lambda x: labels.get(x, x), key="party-pick-" + wid)
                if st.button("保存队伍", key="party-save-" + wid):
                    if len(picked) > 2:
                        st.warning("最多带两位同行，多出来的这次没带上。")
                    e.set_party(picked[:2])
                    st.rerun()
                st.caption("离队的人不会在群聊里发言。")
        with tabs[1]:
            st.markdown('<div class="kicker">PLUGINS / 本世界插件</div>', unsafe_allow_html=True)
            pls = e.plugins()
            for pl in pls:
                on = st.toggle(pl["name"], value=pl["enabled"], key="sc-pl-" + pl["id"])
                if on != pl["enabled"]:
                    e.toggle_plugin(pl["id"], on)
                    st.rerun()
            with st.form("wi-det", clear_on_submit=True):
                txt = st.text_area("写进世界书", placeholder="例：北境守夜人今年缺粮，城门每晚提前一个时辰关。",
                                   height=70, key="wi-txt")
                if st.form_submit_button("记下这条设定") and txt.strip():
                    e.remember("设定：" + txt.strip(), loc_id, wc.ME, "", importance=0.75)
                    st.success("已记下，后续叙事会用到。")
        with tabs[2]:
            st.markdown('<div style="font-size:.84rem;line-height:1.75;color:var(--dim)">'
                        '这会把本世界的对话、事件、记忆、物品与角色面板全部清空，只保留世界书本身。'
                        '清空前会自动备份。</div>', unsafe_allow_html=True)
            arm = st.checkbox("我确认要重开", key="reset-arm-" + wid)
            if st.button("重新开始这个世界", key="reset-yes", disabled=not arm, use_container_width=True):
                backup = e.reset()
                SS.engines["eng-" + wid] = wc.WorldEngine(wid)
                SS._flash = "已重开。旧存档先备份在：" + str(backup)
                st.rerun()


def page_scene() -> None:
    if not wc.WORLDS or SS.get("w") not in wc.WORLD_INDEX:
        SS.page = "hall"
        return
    wid = SS.w
    w = world_meta(wid)
    valid = [x["id"] for x in w["locations"]]
    if SS.l not in valid:
        SS.l = valid[0]
    loc_id = SS.l
    e = engine(wid)
    p = profile()
    card = next((c for c in wc.CHARACTERS if c["name"] == p.get("character")), None)
    e.apply_character(card)
    sheet = e.sheet()
    back("回到《" + w["name"] + "》世界书", "world", w=wid)
    mod_id = str(SS.get("module", ""))
    if not any(m.get("id") == mod_id and m.get("world") == wid for m in wc.MODULES):
        mod_id = ""
        SS.module = ""
    sig = "|".join([wid, mod_id, str(p.get("character", "")), str(p.get("ruleset", "")),
                    ",".join(sorted(pl["id"] for pl in e.plugins() if pl["enabled"])),
                    ",".join(e.party_ids())])
    pending = e.review_entry(loc_id, mod_id, p)
    has_warn = any(i.get("level") == "warn" for i in pending)
    if has_warn and SS.get("review_ack") != sig:
        SS.review_ack = sig
        review_dialog(pending)
    conn = _connector()
    online = conn is not None
    scene_banner(wid, loc_id)
    tools = st.columns([0.9, 0.9, 4.6], gap="small")
    with tools[0]:
        scene_map_popover(e, loc_id)
    with tools[1]:
        scene_detail_popover(wid, loc_id, e, p, sheet, mod_id)
    with tools[2]:
        _pv = next((x["name"] for x in wc.POVS if x["id"] == wc.pov_of(w)), "跑团视角")
        _pl = len(e.players())
        _chip = ('<span class="modechip on">在线 · 模型叙事</span>' if online else
                 '<span class="modechip">离线 · 本地规则</span>')
        st.markdown('<div class="sub" style="text-align:right;font-size:.76rem;padding-top:6px">' +
                    _chip + '叙事视角 · ' + esc(_pv) + (('　·　真人玩家 ' + str(_pl)) if _pl else '') + '</div>',
                    unsafe_allow_html=True)
    left, mid = st.columns([0.66, 3.2], gap="medium")
    with left:
        scene_roster(e, p, sheet, w, loc_id)
    with mid:
        tabs = st.tabs(["现场", "记忆", "时线", "物品", "模组"])
        with tabs[0]:
            st.markdown('<div class="kicker" style="margin-bottom:6px">DIALOGUE / 现场</div>', unsafe_allow_html=True)
            with st.container(key="scene-chat"):
                components.html(chat_html(wid, loc_id), height=540, scrolling=True)
            qs = quick_actions(wid, loc_id)
            if qs:
                qcols = st.columns(len(qs))
                for i, q in enumerate(qs):
                    with qcols[i]:
                        if st.button(q, key="q-" + wid + "-" + loc_id + "-" + str(i), use_container_width=True):
                            with st.spinner("正在落笔……"):
                                e.turn(q, loc_id, connector=conn, module_id=mod_id)
                            st.rerun()
            with st.form("act", clear_on_submit=True):
                c1, c2 = st.columns([5.2, 1.0])
                with c1:
                    typed = st.text_input("行动", placeholder="你要做什么？说，或者做。（Enter 提交）",
                                          label_visibility="collapsed", key="act-text")
                with c2:
                    sent = st.form_submit_button("执行 →", use_container_width=True)
            if sent and typed.strip():
                with st.spinner("正在落笔……"):
                    e.turn(typed.strip(), loc_id, connector=conn, module_id=mod_id)
                st.rerun()
            st.caption("Enter 提交；离线时由本地规则掷骰与写旁白，在线时把世界书、检索到的记忆与最近对话交给模型。")
        with tabs[1]:
            _scene_memory_panel(e, w, loc_id)
        with tabs[2]:
            _scene_timeline_panel(e, p, loc_id)
        with tabs[3]:
            _scene_inventory_panel(e)
        with tabs[4]:
            _scene_module_panel(wid, w, mod_id)

def _connector():
    key = SS.get("api_key", "").strip()
    if not key:
        return None
    try:
        from llm_connector import make_connector, DEFAULT_BASE_URL, DEFAULT_MODEL
        base_url = (SS.get("base_url") or "").strip() or DEFAULT_BASE_URL
        model = (SS.get("model") or "").strip() or DEFAULT_MODEL
        conn = make_connector(key, base_url, model)
        return conn if getattr(conn, "available", False) else None
    except Exception:  # noqa: BLE001 - 在线失败一律回落离线
        return None




# =====================================================================
# 九、新手教程 / 说明书
# =====================================================================
def _tutorial_fill_example() -> None:
    """把示例世界写进创作页状态（不直接发布，用户仍可修改与审阅）。"""
    g = guide.EXAMPLE_WORLD
    SS["_wb_reset"] = False
    SS["wb_name"] = g["name"]
    SS["wb_background"] = g["background"]
    SS["wb_rules_mode"] = "custom"
    SS["wb_rules_text"] = g["rules"]
    SS["_wb_saved_rules_text"] = g["rules"]
    SS["wb_locations_text"] = g["locations"]
    SS["wb_legends_text"] = g["legends"]
    SS["wb_map_mode"] = "text"
    SS["wb_map_text"] = g["map_text"]
    SS["wb_map_image"] = {}
    SS["_wb_saved_ruleset_id"] = "core"
    SS["wb_ruleset_id"] = "core"
    SS["kind"] = "worldbook"


def _tutorial_quick_start() -> None:
    """用示例世界直接发布并进场，给第一次打开的人一条最短路径。"""
    g = guide.EXAMPLE_WORLD
    draft = wa.prepare_draft({
        "name": g["name"],
        "background": g["background"],
        "rules": g["rules"],
        "locations": g["locations"],
        "legends": g["legends"],
        "map": {"mode": "text", "text": g["map_text"]},
    })
    review = wa.audit_worldbook(draft, ruleset_name="", connector=None)
    final = wa.normalize_fields(review.get("fields") or draft, fallback=draft)
    author = profile()["name"]
    payload = wa.build_worldbook_payload(final, rules_mode="custom", ruleset_id="",
                                         author=author, review=review)
    item = cm.publish("worldbook", final["name"] or "雾港纪事", author, payload)
    wid = str((item.get("data") or {}).get("id") or item.get("id") or "")
    meta = wc.WORLD_INDEX.get(wid) or {}
    locs = list(meta.get("locations") or [])
    loc_id = str(locs[0]["id"]) if locs else "start"
    SS.w = wid
    SS.l = loc_id
    SS.module = ""
    SS.kind = "worldbook"
    go("scene", w=wid, l=loc_id)


def page_tutorial() -> None:
    total = len(guide.TUTORIAL_STEPS)
    done = sum(1 for i in range(1, total + 1) if SS.get("tut-done-%d" % i))
    st.markdown(
        '<div class="guide-hero"><div class="gt">'
        '<div class="script">First Steps</div>'
        '<div class="kicker">新手教程 · QUICK START</div>'
        '<h1>第一次翻开夜航，<br>从这里开始。</h1>'
        '<p>七步，从空书架走到第一回合。每一步都有一句该做什么、一个可以点的按钮，'
        '以及一张提示图；做完一步就勾一下，进度会留在这次会话里。也可以先跳到「说明书」查细节。</p>'
        '</div><div class="gi" style="background-image:url(' + guide.GUIDE_IMG + 'scene.jpg)"></div></div>',
        unsafe_allow_html=True)
    if not wc.WORLDS:
        q1, q2 = st.columns([1.45, 3.1])
        with q1:
            if st.button("用示例世界直接开第一局 →", key="tut-quick-start", type="primary", use_container_width=True):
                _tutorial_quick_start()
        with q2:
            st.markdown('<div class="sub" style="padding-top:9px">示例世界《雾港纪事》会自动发布，并直接带你走进旧码头；之后仍可修改或删除。</div>', unsafe_allow_html=True)
    st.progress(done / total, text="教程进度 %d / %d" % (done, total))
    if done == total:
        st.success("七步都走完了。你已经能独立开一局；接下来写什么世界，由你来定。")
    for i, step in enumerate(guide.TUTORIAL_STEPS, start=1):
        with st.expander(step["title"], expanded=(i == 1 and done == 0)):
            st.markdown(step["body"], unsafe_allow_html=True)
            if step.get("img"):
                st.markdown(guide._fig(step["img"], step.get("img_cap", "")), unsafe_allow_html=True)
            action = step.get("action", "none")
            if action == "example":
                if st.button("用示例填进创作页 →", key="tut-example", type="primary"):
                    _tutorial_fill_example()
                    go("create", kind="worldbook")
            elif action == "character":
                if st.button("去做一张角色卡 →", key="tut-character"):
                    go("create", kind="character")
            elif action == "enter_world":
                if wc.WORLDS:
                    _wcols = st.columns(min(3, len(wc.WORLDS)))
                    for _j, _w in enumerate(wc.WORLDS[:3]):
                        with _wcols[_j]:
                            if st.button("进入《" + _w["name"] + "》", key="tut-enter-" + _w["id"],
                                         use_container_width=True):
                                go("scene", w=_w["id"], l=_w["locations"][0]["id"])
                else:
                    st.caption("还没有世界书。先完成第 1 步，发布后再回来点这里。")
            elif action == "manual":
                if st.button("打开完整说明书 →", key="tut-manual"):
                    go("manual")
            st.checkbox("这一步我完成了", key="tut-done-%d" % i)
    c1, c2, _ = st.columns([1.2, 1.2, 2.6])
    with c1:
        if st.button("去世界大厅 →", key="tut-hall", use_container_width=True):
            go("hall")
    with c2:
        if st.button("重置教程勾选", key="tut-reset", use_container_width=True):
            for i in range(1, total + 1):
                SS.pop("tut-done-%d" % i, None)
            st.rerun()


def page_manual() -> None:
    pdf = ROOT / "static" / "world" / "guide" / "夜航世界书-使用说明书.pdf"
    if pdf.exists():
        dl1, dl2, _ = st.columns([1.35, 1.0, 3.5])
        with dl1:
            st.download_button("下载 PDF 版说明书", data=pdf.read_bytes(),
                               file_name="夜航世界书-使用说明书.pdf", mime="application/pdf",
                               use_container_width=True, key="manual-pdf")
        with dl2:
            if st.button("打开新手教程 →", key="manual-tutorial", use_container_width=True):
                go("tutorial")
    st.markdown(guide.manual_html(), unsafe_allow_html=True)
    c1, c2, _ = st.columns([1.2, 1.2, 2.6])
    with c1:
        if st.button("去世界大厅 →", key="manual-hall", use_container_width=True):
            go("hall")
    with c2:
        if st.button("写第一本世界书 →", key="manual-create", use_container_width=True, type="primary"):
            SS.kind = "worldbook"
            go("create")


# =====================================================================
# 路由
# =====================================================================
PAGES = {
    "hall": page_hall,
    "worlds": page_worlds,
    "world": page_world,
    "chars": page_chars,
    "rules": page_rules,
    "mods": page_mods,
    "plugins": page_plugins,
    "create": page_create,
    "tutorial": page_tutorial,
    "manual": page_manual,
    "me": page_me,
    "scene": page_scene,
}

_qp = st.query_params
# 只在本次会话第一次加载时读地址栏；之后以 session_state 为准，
# 否则点顶栏导航会被地址栏里的旧 ?page= 覆盖回去（这就是按钮"不管用"的原因）。
if not SS.get("_booted"):
    if _qp.get("w") in wc.WORLD_INDEX:
        SS.w = _qp.get("w")
    if _qp.get("l"):
        SS.l = _qp.get("l")
    if _qp.get("page") in PAGES:
        SS.page = _qp.get("page")
    SS._booted = True

sidebar_nav()
topbar()

if SS.page in ("world", "scene") and SS.get("w") not in wc.WORLD_INDEX:
    SS.page = "hall"
try:
    PAGES.get(SS.page, page_hall)()
except Exception as exc:  # noqa: BLE001 - 页面级错误不应把整本存档带走
    traceback.print_exc()
    st.markdown('<div class="err-card"><div class="err-k">RECOVERABLE ERROR / 可恢复错误</div>'
                '<h3>这一页没能画出来。</h3>'
                '<p>存档还在原处，事件流水没有被写坏。可以回到大厅换一页继续；'
                '如果是某个世界的数据损坏，先在「我」里导出全部存档，再动手修。</p>'
                '</div>', unsafe_allow_html=True)
    st.caption("错误：" + str(exc))
    with st.expander("技术细节（可复制给开发者）", expanded=False):
        st.code(traceback.format_exc(), language="text")
    if st.button("← 回到大厅", key="err-home"):
        SS.page = "hall"
        st.rerun()
