"""夜航 · 世界书 —— 前端（Streamlit）。

一次只渲染一页：sidebar_nav() 切页，PAGES 表决定调用哪个 page_* 函数。
页面由「世界大厅 / 世界书 / 角色 / 对话 / 创作 / 新手教程 / 说明书 / 我」组成，
场景页是四栏书页（角色状态+日志 / 对话框+输入栏 / 地图+骰子与选项）。

想改界面，按这个顺序找：
  · 版式与配色        -> static/world/book.css（从文件读取后内联注入）
  · 页面结构          -> 本文件的 page_* 函数，每个页面一个函数
  · 场景四栏的样式钩子 -> 容器 key：sc-deck / sc-status / sc-log / sc-dialog / sc-input / sc-mapbox / sc-roll
  · 插件登记          -> plugin_registry.py；引擎行为 -> world_core.py
  · 回合、旅行、记忆   -> world_core.py、world_map.py、conversations.py、script_store.py
  · 桌面启动          -> run_desktop.py（只起本机服务 + 自带原生 WebView2 窗口）

数据：data/worlds/<id>/（世界与事件）、data/conversations/<id>/（每场对话）、
data/scripts.json、data/community/；都以本地文件形式保存，不上传任何服务器。
"""
from __future__ import annotations

import base64
import io
import json
import os
import random
import re
import time
import traceback
import zipfile
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import community as cm
import content_forge as cf
import conversations as cv
import guide_content as guide
import script_store as sm
import world_audit as wa
import world_core as wc
import world_map as wm

ROOT = Path(__file__).parent
APP_VERSION = "2.4.0"

st.set_page_config(page_title="夜航 · 世界书", layout="wide",
                   initial_sidebar_state="expanded")

SS = st.session_state
SS.setdefault("page", "hall")
SS.setdefault("w", "")
SS.setdefault("l", "gate")
SS.setdefault("module", "")
SS.setdefault("c", "")
SS.setdefault("dlg_step", 1)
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
       ("dialogue", "对话", "话"), ("create", "创作", "创"), ("tutorial", "新手教程", "学"),
       ("manual", "说明书", "典"), ("me", "我", "我")]

cm.register()


def esc(t) -> str:
    """HTML 转义：所有拼进 st.markdown 的用户内容都必须先过这里。"""
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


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
        if "c" in kw:
            st.query_params["c"] = kw["c"]
    except Exception:  # noqa: BLE001 - 老版本 Streamlit 没有 query_params
        pass
    st.rerun()


def engine(wid: str) -> wc.WorldEngine:
    key = "eng-" + wid
    if key not in SS.engines:
        SS.engines[key] = wc.WorldEngine(wid)
    return SS.engines[key]


def conv_engine(cid: str) -> wc.WorldEngine:
    """一场对话的独立引擎：自己的事件、记忆、场景与地图解锁。"""
    key = "conv-" + cid
    if key not in SS.engines:
        SS.engines[key] = cv.engine_for(cid)
    return SS.engines[key]


def active_conversation() -> dict | None:
    cid = str(SS.get("c") or "")
    return cv.load_conversation(cid) if cid else None


def _all_conversations() -> list[dict]:
    return cv.list_conversations()


def _forget_conversation(cid: str) -> None:
    SS.engines.pop("conv-" + cid, None)
    if SS.get("c") == cid:
        SS.c = ""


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


def npc_color(wid: str, name: str, e: wc.WorldEngine | None = None) -> str:
    e = e or engine(wid)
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
            base = c.get("color") or c.get("accent") or base
        else:
            used.append(c.get("color") or c.get("accent") or "#b9a98c")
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


def party_names(wid: str, e: wc.WorldEngine | None = None) -> set:
    names = {profile()["name"], "你"}
    for c in (e or engine(wid)).party():
        names.add(c["name"])
    return names


def known_speakers(wid: str, e: wc.WorldEngine | None = None) -> set:
    eng = e or engine(wid)
    out = {n["name"] for n in eng.npcs()}
    out |= {c["name"] for c in eng.party()}
    out |= party_names(wid, eng)
    return out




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
        out.append(".stApp .ch{opacity:1!important;transform:none!important;filter:none!important}")
        out.append('.stApp .hero .script,.stApp div[data-testid="stButton"]>button p::before{clip-path:none!important;opacity:1!important}')
        out.append('.stApp div[data-testid="stButton"]>button p::after{clip-path:none!important}')
        out.append('.stApp div[data-testid="stButton"]>button::after{display:none!important}')
    return "\n".join(out)


# 大段 CSS 放在 static/world/book.css，便于单独阅读与修改；
# 这里读取后内联注入（Streamlit 的静态服务对 .css 返回 text/plain，<link> 会被浏览器拒绝）。
# 少量随用户偏好变化的规则仍由 _ui_prefs_css() 动态生成。
BOOK_CSS_URL = "/app/static/world/book.css"
_BOOK_CSS_FILE = Path(__file__).resolve().parent / "static" / "world" / "book.css"


@lru_cache(maxsize=1)
def _book_css_text() -> str:
    """读取书页主题（一次读取，进程内缓存）。"""
    return _BOOK_CSS_FILE.read_text(encoding="utf-8")


def _book_styles() -> None:
    """挂载书页主题样式与用户偏好覆盖。"""
    st.markdown("<style>" + _book_css_text() + "</style>", unsafe_allow_html=True)
    st.markdown("<style>" + _ui_prefs_css() + "</style>", unsafe_allow_html=True)


_book_styles()


def _type_chars(text: str, start: float = 0.08, step: float = 0.05) -> str:
    """把文字拆成逐字显形的 span（报纸书页式的打字机入场）。"""
    out = []
    for i, ch in enumerate(str(text)):
        if ch == " ":
            out.append("&nbsp;")
        elif ch == "\n":
            out.append("<br>")
        else:
            out.append('<span class="ch" style="animation-delay:%.2fs">%s</span>' % (start + i * step, esc(ch)))
    return "".join(out)


def _book_motion() -> None:
    """只在本次会话首次进入时播放逐字 / 钢笔入场，之后保持静止。

    早先的纸面遮罩会在 Streamlit 重跑的空档盖住旧页、再淡出，造成切换时「白一下」和
    额外等待；现在不盖任何整屏遮罩：首次入场计时结束后给 html 加 nv-rest，用户一点按钮
    也立刻进入静止态，页面切换只让 Streamlit 自己替换内容。
    """
    components.html(r"""<script>
(function(){
  try{
    var P = window.parent, D = P.document;
    D.documentElement.setAttribute('data-nv-motion','1');
    function rest(){ D.documentElement.classList.add('nv-rest'); }
    try{
      if(P.sessionStorage.getItem('nv-intro-seen') === '1'){
        rest();
      }else{
        P.sessionStorage.setItem('nv-intro-seen','1');
        P.setTimeout(rest, 2900);
      }
    }catch(e){ rest(); }
    if (P.__nvQuietBound) return;
    P.__nvQuietBound = true;
    D.addEventListener('click', function(ev){
      var el = ev.target;
      if (el && el.closest && el.closest('button')) rest();
    }, true);
  }catch(e){}
})();
</script>""", height=0)


def sidebar_nav() -> None:
    """左侧导航：完整中文标签 + 圆形单字徽记。"""
    active_page = SS.page
    with st.sidebar:
        st.markdown('<div class="rail-brand">夜航</div>', unsafe_allow_html=True)
        for key, label, glyph in NAV:
            on = active_page == key
            if active_page == "world" and key == "worlds":
                on = True
            if active_page in ("scene", "dialogue") and key == "dialogue":
                on = True
            if st.button(label, key="rail-" + key,
                         type="primary" if on else "tertiary",
                         use_container_width=False):
                go(key)


def topbar() -> None:
    page = SS.page
    label = next((l for k, l, _ in NAV if k == page), "世界书")
    if page == "world":
        label = "世界书"
    if page == "scene":
        label = "对话"
    world_name = ""
    if page == "world" and SS.get("w") in wc.WORLD_INDEX:
        world_name = " / " + wc.WORLD_INDEX[SS.w]["name"]
    if page in ("scene", "dialogue") and SS.get("c"):
        _rec = cv.load_conversation(SS.c)
        if _rec:
            world_name = " / " + str(_rec.get("title") or _rec.get("main_name") or "")
    bits = []
    if wc.WORLDS:
        bits.append("WORLDS " + str(len(wc.WORLDS)).zfill(2))
        bits.append("LOCATIONS " + str(sum(_location_count(w) for w in wc.WORLDS)).zfill(2))
    else:
        bits.append("FIRST SHELF")
    bits.append("PLUGINS " + str(len(wc.PLUGINS)).zfill(2))
    bits.append("EVENT-SOURCED")
    st.markdown(
        '<div class="pagehead"><div class="ph-t"><b>' + _type_chars(label + world_name, 0.02, 0.055) +
        '</b><span>' + _type_chars("WORLDBOOK ENGINE / D&D", 0.08, 0.022) + '</span></div>'
        '<div class="ph-r">' + _type_chars(" · ".join(bits), 0.2, 0.012) + '</div></div>', unsafe_allow_html=True)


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
_PLUGIN_ICON_DIR = ROOT / "static" / "world" / "icons"
_PLUGIN_ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII")


def plugin_icon_html(pl: dict, idx: int) -> str:
    """Plugin bookmark frame: use static/world/icons/<id>.{svg,png,webp} when the author supplies one."""
    pid = str(pl.get("id") or "")
    if pid:
        for ext in ("svg", "png", "webp"):
            if (_PLUGIN_ICON_DIR / (pid + "." + ext)).is_file():
                return ('<span class="pl-frame has-art"><img src="/app/static/world/icons/' + esc(pid) + "." + ext +
                        '" alt="' + esc(pl.get("name", "")) + '"></span>')
    roman = _PLUGIN_ROMAN[idx] if idx < len(_PLUGIN_ROMAN) else str(idx + 1)
    return '<span class="pl-frame" aria-hidden="true"><i>' + roman + '</i></span>'


def page_hall() -> None:
    empty = not wc.WORLDS
    if empty:
        st.markdown(
            '<div class="hero hero-compact"><div class="hero-grid"><div>'
            '<div class="script">A Library of Imagined Worlds</div>'
            '<div class="kicker">01 — THE FIRST SHELF / 第一本书</div>'
            '<h1>' + _type_chars("写下第一本，", .16, .07) + '<br><span class="hl">' + _type_chars("再走进去。", .62, .07) + '</span></h1>'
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
            '<h2>' + _type_chars("书架上还没有书，正好由你来写第一本。", .5, .045) + '</h2>'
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
            '<h1>' + _type_chars("挑一本书，", .16, .07) + '<br><span class="hl">' + _type_chars("再走进去。", .52, .07) + '</span></h1>'
            '<p>这不是一间聊天室，而是一座有年表、有势力、有规矩的藏书楼。每一个世界都是一本厚书：谁在掌权，谁在暗处记账，哪一条规矩会在第三幕要你的命，全都写在纸页上。你带着自己的角色走进去，说过的话、欠下的人情、结下的仇怨，都会被同一套记忆引擎逐条记下——关掉页面再回来，他们仍然认得你。</p>'
            '<div class="hero-quote">“Every world is a book; every choice, a page.”</div>'
            '</div><div class="hero-spec">'
            '<div class="hr-row"><span>WORLDS / 世界</span><b>' + str(len(wc.WORLDS)).zfill(2) + '</b></div>'
            '<div class="hr-row"><span>LOCATIONS / 地点</span><b>' + str(sum(_location_count(w) for w in wc.WORLDS)) + '</b></div>'
            '<div class="hr-row"><span>SCRIPTS / 剧本</span><b>' + str(len(sm.all_scripts())).zfill(2) + '</b></div>'
            '<div class="hr-row"><span>PLUGINS / 插件</span><b>' + str(len(wc.PLUGINS)).zfill(2) + '</b></div>'
            '<div class="hr-row"><span>ENGINE / 引擎</span><b>v' + APP_VERSION + '</b></div>'
            '<div class="hr-note">先挑世界，再挑身份。每一本都从第一页开始，你写下的每一句，都会留在书脊里。</div>'
            '</div></div></div>', unsafe_allow_html=True)
        st.markdown('<div class="howto"><b>怎么开始</b>'
                    '<span>01&nbsp; 挑一本世界书，把世界观读完</span>'
                    '<span>02&nbsp; 选一张角色卡，或当场自己写一个</span>'
                    '<span>03&nbsp; 挑个地点走进去，说第一句话</span></div>',
                    unsafe_allow_html=True)
        cta = st.columns([1.55, 3.45])[0]
        with cta:
            if st.button("创建一本世界 →", key="hall-create", type="primary", use_container_width=True):
                SS.kind = "worldbook"
                go("create")
        c1, c2 = st.columns([2.5, 1.0])
        with c1:
            section("AVAILABLE WORLDS / " + str(len(wc.WORLDS)) + " 本已开放")
            for idx, w in enumerate(wc.WORLDS, start=1):
                rounds = engine(w["id"]).messages()
                rnd = sum(1 for m in rounds if m.get("role") == "user")
                st.markdown(
                    '<div class="wrow"><div class="no">' + str(idx).zfill(2) + '</div>' +
                    '<div><h3>' + _type_chars(w["name"], .2, .055) + '</h3>'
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
                    if st.button("对话", key="dlg-" + w["id"], use_container_width=True):
                        go("dialogue", w=w["id"])
        with c2:
            section("SYSTEM / 当前配置")
            p = profile()
            st.markdown('<div class="spec">'
                        '<div class="row"><span>玩家</span><b>' + esc(p["name"]) + '</b></div>'
                        '<div class="row"><span>主色</span><b style="color:' + p["color"] + '">' + p["color"] + '</b></div>'
                        '<div class="row"><span>规则书</span><b>' + esc(next((r["name"] for r in wc.RULESETS if r["id"] == p["ruleset"]), "核心 D20")) + '</b></div>'
                        '<div class="row"><span>世界</span><b>' + str(len(wc.WORLDS)).zfill(2) + '</b></div>'
                        '<div class="row"><span>地点</span><b>' + str(sum(_location_count(w) for w in wc.WORLDS)) + '</b></div>'
                        '<div class="row"><span>剧本</span><b>' + str(len(sm.all_scripts())) + '</b></div>'
                        '<div class="row"><span>插件</span><b>' + str(len(wc.PLUGINS)).zfill(2) + ' 官方</b></div>'
                        '<div class="row"><span>引擎</span><b>v' + APP_VERSION + '</b></div>'
                        '</div>', unsafe_allow_html=True)
            st.markdown('<div class="sub" style="margin-top:10px">对话会落进事件流水。关掉浏览器，存档还在。</div>', unsafe_allow_html=True)
            if st.button("去做一张角色卡 →", use_container_width=True):
                go("chars")

    section("PLUGINS / 官方 " + str(len(wc.PLUGINS)) + " 件")
    st.markdown('<div class="sub" style="margin:-4px 0 8px">八件插件随引擎出厂：物品栏、地图、角色面板、世界输入、时线、动态视觉、人味语感与时间。在场景或世界书的设置里逐项开关，它们不占独立页面，只在需要时出现；卡片上的框位留给作者亲手设计的图标。</div>',
                unsafe_allow_html=True)
    cols = st.columns(2)
    for i, pl in enumerate(wc.PLUGINS):
        with cols[i % len(cols)]:
            st.markdown('<div class="plrow"><div class="pl-ico">' + plugin_icon_html(pl, i) +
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
        st.markdown('<div class="kicker">WORLD FILE / ' + w["id"].upper() + '</div>'
                    '<h3 style="margin:.15rem 0 .2rem;font-size:1.7rem">' + _type_chars(w["name"], .15, .055) + '</h3>'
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
            if st.button("开启对话", key="enter-" + w["id"], use_container_width=True):
                go("dialogue", w=w["id"])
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
    st.markdown('<div class="banner"><div class="meta">WORLD FILE / ' + wid.upper() + '</div>'
                '<div class="txt"><div class="kicker">' + esc(w["era"]) + '</div>'
                '<h2>' + _type_chars(w["name"], .12, .06) + '</h2>'
                '<div class="sub">' + esc(w["subtitle"]) + '</div>'
                '<div class="tags" style="margin-top:8px">' +
                "".join('<span class="tag">' + esc(t) + '</span>' for t in w["tags"]) +
                '<span class="tag">难度 ' + esc(w["difficulty"]) + '</span></div></div></div>',
                unsafe_allow_html=True)

    left, right = st.columns([2.06, 1.0])
    with left:
        _bg = str(w.get("background") or "").strip()
        _rules = book.get("rules") or []
        _map_html = _custom_map_html(w.get("map")) or "vector"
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
                    '<div class="fact"><b>' + esc((h.get("when", "未记年") if isinstance(h, dict) else "未记年")) + '</b><div class="why">' +
                    esc((h.get("what", "") if isinstance(h, dict) else str(h))) + '</div></div>' for h in (book.get("history") or [])),
                    unsafe_allow_html=True)
        if "factions" in _tabmap:
            with _tabmap["factions"]:
                st.markdown("".join(
                    '<div class="fact"><b>' + esc((f.get("name", "") if isinstance(f, dict) else str(f))) + '</b> <span class="chip">' +
                    esc((f.get("stance", "") if isinstance(f, dict) else "")) + '</span>'
                    '<div class="why">' + esc((f.get("desc", "") if isinstance(f, dict) else "")) + '</div></div>'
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
                _world_map_widget(wid, w)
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
        section("DIALOGUE / 开启一场对话")
        st.markdown('<div class="sub" style="color:var(--muted);font-size:.82rem;margin-bottom:6px">'
                    '对话会先选这本书的剧本、DLC、出场人物与叙述视角，再进入场景。'
                    '每场对话有自己独立的事件、记忆与地图解锁。</div>', unsafe_allow_html=True)
        if st.button("开启一场对话 →", key="world-dialogue-" + wid, type="primary", use_container_width=True):
            go("dialogue", w=wid)
        _wconvs = [x for x in _all_conversations() if x.get("main_world") == wid]
        if _wconvs:
            st.caption("这本书已经有 " + str(len(_wconvs)) + " 场对话；到「对话」页可以继续或删除。")

        section("SCRIPTS / 剧本")
        _scripts = sm.scripts_for(wid)
        if _scripts:
            for _sc in _scripts:
                _perms = sm.normalize_permissions(_sc.get("permissions"))
                _ptxt = " · ".join(k for k, _n, _d in sm.PERMISSION_LABELS if _perms.get(k))
                st.markdown('<div class="script-card"><div class="sc-top"><b>《' + esc(_sc.get("title", "")) +
                            '》</b><span class="sc-meta">' + esc(" · ".join(x for x in [_sc.get("level", ""), _sc.get("players", ""), _sc.get("length", "")] if x)) +
                            '</span></div><div class="sc-pitch">' + esc(_sc.get("pitch", "")) + '</div>' +
                            '<div class="perm-line">' + esc(_ptxt or "全部收窄") + '</div></div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="sub" style="color:var(--muted);font-size:.82rem;margin-bottom:6px">'
                        '这本书还没有剧本。没有剧本也能开对话，只是叙事会更自由。</div>', unsafe_allow_html=True)
        with st.expander("＋ 写一个剧本", expanded=bool(SS.get("scr_open_" + wid))):
            _script_studio(wid, w)

        section("DLC / 世界书补丁")
        _dlcs = cv.dlc_worlds_for(wid)
        if _dlcs:
            for _d in _dlcs:
                _dtitle = _d.get("name", "DLC")
                if st.button("翻开 DLC · " + _dtitle, key="dlc-open-" + wid + "-" + str(_d.get("id")), use_container_width=True):
                    go("world", w=_d.get("id"))
        else:
            st.markdown('<div class="sub" style="color:var(--muted);font-size:.82rem;margin-bottom:6px">'
                        'DLC 是一本增量补丁世界书：只追加新地点、新人物、新规则，不重写主书。</div>', unsafe_allow_html=True)
        if st.button("＋ 写一本 DLC 世界书", key="world-dlc-new-" + wid, use_container_width=True):
            SS.kind = "worldbook"
            SS.wb_dlc_parent = wid
            go("create", kind="worldbook", wb_dlc_parent=wid)

        section("RULESET / 规则")
        _cur_rid = str(w.get("ruleset") or profile().get("ruleset") or "")
        cur = next((r for r in wc.RULESETS if r["id"] == _cur_rid), wc.RULESETS[0])
        _rk = ("本世界书套用 · " if w.get("ruleset") else "当前规则书 · ")
        st.markdown('<div class="card" style="padding:12px"><div class="kicker">' + esc(_rk + cur["name"]) + '</div>'
                    '<div class="sub" style="font-size:.8rem;margin-top:4px">' + esc(cur["desc"]) + '</div>'
                    '<div class="sub" style="font-size:.78rem;margin-top:6px">规则只决定怎么判定成败；'
                    '世界自己的魔法浓度与法则写在上面「规则」里。</div></div>',
                    unsafe_allow_html=True)
        if st.button("去看角色库 →", key="world-chars-" + wid, use_container_width=True):
            go("chars", w=wid)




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
# 四、创作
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


_V2_CREATE_KINDS = [("worldbook", "世界书"), ("dlc", "DLC 世界书"), ("script", "剧本"),
                    ("character", "角色")]
_V2_CREATE_HINTS = {
    "worldbook": "写一本主世界书。把设定、规则、地点、传说混在一段里也可以，点「拆成草稿」后会被整理成可逐栏修改的草稿；地图可以先留空，引擎会按地点生成多层地图。",
    "dlc": "DLC 世界书是对一本主世界书的增量补丁：只写新增的地点、传说、规则或人物。发布时选好父世界书，主书同名内容优先，DLC 只补缺口。",
    "script": "剧本必须挂在一本世界书下。写清梗概、三幕、钩子与报酬；发布时可以决定玩家能否自定义开局、自建人物、选 DLC 剧本或切换叙述视角。",
    "character": "写一句人物构想，或者贴一张角色卡。拆成草稿后可以改名字、身份、一句话、三项属性、装备与颜色。",
}


def _v2_main_worlds() -> list[dict]:
    return [w for w in wc.WORLDS if not w.get("dlc_parent")]


def _v2_parse_draft(kind: str, text: str) -> dict:
    res = cf.ai_forge(text, _connector())
    bundle = res.get("bundle") or {}
    engine = str(res.get("engine") or "local")
    note = str(res.get("note") or "")
    if kind in ("worldbook", "dlc"):
        fields = wa.normalize_fields(bundle.get("worldbook") or {})
        if not str(fields.get("name") or "").strip():
            fields["name"] = "导入的世界"
        if not str(fields.get("background") or "").strip():
            fields["background"] = "这本书的第一页还是空白；可以先写下一句背景。"
        return {"kind": kind, "fields": fields, "engine": engine, "note": note}
    if kind == "script":
        mod = cf.normalize_module(bundle.get("module") or {}) or {}
        lines = [x.strip() for x in text.splitlines() if x.strip()]
        if not mod.get("title"):
            mod = {
                "title": (lines[0][:40] if lines else "未命名剧本"),
                "pitch": " ".join(lines[1:]) if len(lines) > 1 else (lines[0] if lines else ""),
                "level": "1–3 级", "players": "1–4 人", "length": "2 次聚会",
                "scenes": (lines[1:4] if len(lines) > 1 else [text]),
                "hooks": [], "reward": "一段没人记得的往事。",
            }
        fields = {
            "title": str(mod.get("title") or ""),
            "pitch": str(mod.get("pitch") or ""),
            "scenes": list(mod.get("scenes") or []),
            "hooks": list(mod.get("hooks") or []),
            "reward": str(mod.get("reward") or "一段没人记得的往事。"),
            "level": str(mod.get("level") or "1–3 级"),
            "players": str(mod.get("players") or "1–4 人"),
            "length": str(mod.get("length") or "2 次聚会"),
            "permissions": dict(sm.DEFAULT_PERMISSIONS),
            "dlc_worlds": [],
            "ai_check": {},
        }
        return {"kind": "script", "fields": fields, "engine": engine, "note": note}
    chars = bundle.get("characters") or []
    ch = cf.normalize_character(chars[0]) if chars else None
    if not ch:
        first = next((x.strip() for x in text.splitlines() if x.strip()), "旅人")
        ch = {
            "name": first[:12] or "旅人",
            "role": "旅人",
            "line": first[:40],
            "stats": {"体质": 6, "理智": 6, "声望": 4},
            "gear": [],
        }
    return {"kind": "character", "fields": ch, "engine": engine, "note": note}


def _v2_publish_world(fields: dict, author: str, dlc_parent: str = "") -> tuple[dict, str]:
    draft = wa.prepare_draft(dict(fields or {}, dlc_parent=dlc_parent))
    if not str(draft.get("name") or "").strip() or not str(draft.get("background") or "").strip():
        raise cf.ForgeError("世界书至少要有名称和背景。")
    if dlc_parent:
        review = {"engine": "local", "flagged": False, "issues": [], "fields": draft, "changed": False}
    else:
        review = wa.audit_worldbook(draft, ruleset_name="", connector=_connector())
        draft = wa.normalize_fields(review.get("fields") or draft, fallback=draft)
    payload = wa.build_worldbook_payload(draft, rules_mode="custom", ruleset_id="",
                                         author=author, review=review,
                                         seed=str(draft.get("name") or ""), dlc_parent=dlc_parent)
    item = cm.publish("worldbook", str(draft.get("name") or "未命名世界"), author, payload)
    wid = str((item.get("data") or {}).get("id") or item.get("id") or "")
    return item, wid


def _v2_script_check(data: dict, connector, use_ai: bool) -> dict:
    issues: list[dict] = []
    if not str(data.get("title") or "").strip():
        issues.append({"title": "缺标题", "detail": "剧本没有名字，玩家在对话创建页认不出它。", "fix": "补一个 40 字内的标题。"})
    if not data.get("scenes"):
        issues.append({"title": "还没有三幕", "detail": "没有场景的剧本无法按幕推进。", "fix": "至少写三幕，每幕一行。"})
    if not data.get("hooks"):
        issues.append({"title": "没有钩子", "detail": "玩家不知道该从哪里进入故事。", "fix": "补 1–3 条能直接开场的钩子。"})
    if use_ai and connector is not None and getattr(connector, "available", False):
        try:
            from llm_connector import extract_json_block
            payload = json.dumps(data, ensure_ascii=False)[:5000]
            reply = connector.chat([
                {"role": "system",
                 "content": "你是夜航的剧本校对。检查这份 JSON 剧本是否有缺失、矛盾或会让开局卡住的地方。只输出 JSON：{\"issues\":[{\"title\":\"\",\"detail\":\"\",\"fix\":\"\"}]}，最多 6 条；没问题就空数组。"},
                {"role": "user", "content": payload},
            ], temperature=0.2, max_tokens=700)
            obj = extract_json_block(reply)
            for it in (obj.get("issues") if isinstance(obj, dict) else []) or []:
                if isinstance(it, dict) and it.get("title"):
                    issues.append({"title": str(it.get("title")), "detail": str(it.get("detail")),
                                   "fix": str(it.get("fix"))})
            return {"engine": "ai", "issues": issues[:8], "checked_at": time.strftime("%Y-%m-%d %H:%M")}
        except Exception as exc:  # noqa: BLE001 - 校验失败不拦发布
            issues.append({"title": "AI 校验没跑完", "detail": str(exc)[:120], "fix": "可以继续保存，稍后手动检查。"})
    return {"engine": "local", "issues": issues[:8], "checked_at": time.strftime("%Y-%m-%d %H:%M")}


def page_create() -> None:
    section("CREATION STUDIO / 创作")
    st.markdown('<div class="sub" style="color:var(--muted);font-size:.86rem;margin-bottom:10px">'
                '这里只写四样东西：主世界书、DLC 世界书、剧本、角色。规则是世界书里的条目；'
                '写一大段也可以，先拆成草稿，再逐栏修改、保存。所有内容只存在本机。</div>',
                unsafe_allow_html=True)
    _flash()
    author = profile()["name"]

    # 教程把示例写进 wb_* 状态时，转成 v2 草稿，避免旧入口失效。
    if SS.pop("_tutorial_wb_seed", False):
        g = guide.EXAMPLE_WORLD
        SS["crt_draft"] = {
            "kind": "worldbook", "engine": "local", "note": "已填进示例世界，可以直接改，也可以点「发布世界书」。",
            "fields": wa.normalize_fields({
                "name": g.get("name"), "background": g.get("background"),
                "rules": g.get("rules"), "locations": g.get("locations"),
                "legends": g.get("legends"),
                "map": {"mode": "text", "text": g.get("map_text", "")},
            }),
        }
        SS["crt_nonce"] = int(SS.get("crt_nonce") or 0) + 1
        SS["kind"] = "worldbook"

    kinds = _V2_CREATE_KINDS
    keys = [k for k, _ in kinds]
    labels = [v for _, v in kinds]
    want = SS.get("kind", "worldbook")
    idx = keys.index(want) if want in keys else 0
    picked = st.radio("创作类型", labels, index=idx, horizontal=True, label_visibility="collapsed")
    kind = keys[labels.index(picked)]
    SS.kind = kind
    st.markdown('<div class="card" style="padding:9px 14px;margin:2px 0 8px"><div class="sub" style="font-size:.84rem">' +
                _V2_CREATE_HINTS.get(kind, "") + '</div></div>', unsafe_allow_html=True)
    st.markdown('<div class="sub" style="font-size:.76rem;margin:2px 0 10px">作者：' + esc(author) +
                ' · 发布即公开在本机广场，可随时删除。</div>', unsafe_allow_html=True)

    parent = ""
    if kind == "dlc":
        mains = _v2_main_worlds()
        if not mains:
            st.markdown('<div class="emptybig"><div class="kicker">DLC / 先有主世界书</div>'
                        '<h2>先写一本主世界书。</h2><p class="lead">DLC 世界书只能给已有主书补充内容；'
                        '先切换到「世界书」写一本，再回来做 DLC。</p></div>', unsafe_allow_html=True)
            return
        ids = [w["id"] for w in mains]
        if SS.get("crt_dlc_parent") not in ids:
            SS["crt_dlc_parent"] = SS.get("w") if SS.get("w") in ids else ids[0]
        parent = st.selectbox("父世界书（主书）", ids, key="crt_dlc_parent",
                              format_func=lambda x: wc.WORLD_INDEX.get(x, {}).get("name", x))
    elif kind == "script":
        all_ids = [w["id"] for w in wc.WORLDS]
        if not all_ids:
            st.markdown('<div class="emptybig"><div class="kicker">SCRIPT / 先有世界</div>'
                        '<h2>剧本需要依附一本世界书。</h2><p class="lead">先发布一本主世界书，再回来给它写三幕剧本。</p></div>',
                        unsafe_allow_html=True)
            return
        if SS.get("crt_script_parent") not in all_ids:
            SS["crt_script_parent"] = SS.get("w") if SS.get("w") in all_ids else all_ids[0]
        parent = st.selectbox("挂在哪本世界书下", all_ids, key="crt_script_parent",
                              format_func=lambda x: wc.WORLD_INDEX.get(x, {}).get("name", x))

    text_key = "crt_text_" + kind
    st.markdown('<div class="kicker" style="margin-top:4px">01 · 把想法写在这里</div>', unsafe_allow_html=True)
    if kind in ("worldbook", "dlc"):
        placeholder = ("把世界设定、规则、地点、传说直接贴在这里。也可以只写一句构想，例如：\n"
                       "一座退潮时才露出第二层城区的雾港，守夜人用记忆换灯油。")
    elif kind == "script":
        placeholder = ("写一个三幕短剧本：谁要什么、谁挡路、代价是什么。例如：\n"
                       "第一幕 旧码头：守夜人拦住玩家，灯油只剩最后一夜。\n"
                       "第二幕 灯塔：有人先开了枪。\n"
                       "第三幕 雾里：交出名字，才能点亮灯。")
    else:
        placeholder = ("写一句人物构想，或者贴一张角色卡：\n"
                       "赛拉，雾港守夜人，话少但记得每一盏灯；体质 6 / 理智 8 / 声望 4；带一盏旧灯。")
    st.text_area("创作原料", height=200, key=text_key, placeholder=placeholder, label_visibility="collapsed")
    st.caption("本地规则也能拆；在「我 → 在线叙事」填了 Key 后，会先用 AI 拆栏，再用本地规则兜底。")

    if st.button("拆成草稿 →", key="crt-parse", type="primary", use_container_width=True):
        text = str(SS.get(text_key) or "").strip()
        if not text:
            st.warning("先写一点内容，再拆成草稿。")
        else:
            with st.spinner("正在拆栏：世界书 / 剧本 / 角色……"):
                draft = _v2_parse_draft(kind, text)
            draft["parent"] = parent
            SS["crt_draft"] = draft
            SS["crt_nonce"] = int(SS.get("crt_nonce") or 0) + 1
            st.rerun()

    draft = SS.get("crt_draft")
    if not isinstance(draft, dict) or draft.get("kind") != kind:
        draft = None

    if draft:
        prefix = "crt_f_%d_" % int(SS.get("crt_nonce") or 0)
        eng = "AI 拆分" if draft.get("engine") == "ai" else "本地拆分"
        st.markdown('<div class="kicker" style="margin-top:14px">02 · 预览与修改 · ' + eng + '</div>', unsafe_allow_html=True)
        if draft.get("note"):
            st.info(str(draft.get("note")))
        fields = draft.get("fields") or {}

        if kind in ("worldbook", "dlc"):
            st.text_input("世界书名称", value=str(fields.get("name") or ""), max_chars=wa.MAX_NAME,
                          key=prefix + "name")
            st.text_area("背景", value=str(fields.get("background") or ""), height=190,
                         key=prefix + "background")
            st.text_area("规则（每行一条）", value="\n".join(str(x) for x in (fields.get("rules") or [])),
                         height=100, key=prefix + "rules")
            st.text_area("地点（每行一处：名称|描述|钩子）",
                         value=_wb_locations_text(list(fields.get("locations") or [])),
                         height=120, key=prefix + "locations")
            st.text_area("传说（每行一条）", value="\n".join(str(x) for x in (fields.get("legends") or [])),
                         height=100, key=prefix + "legends")
            _map = fields.get("map") or {}
            _map_text = str(_map.get("text") or "") if _map.get("mode") == "text" else ""
            st.text_input("文字地图（可选）", value=_map_text, max_chars=wa.MAX_MAP_TEXT,
                          key=prefix + "map")
            if kind == "dlc":
                st.caption("父世界书：" + esc(wc.WORLD_INDEX.get(parent, {}).get("name", parent)) +
                           "。同名地点、规则与传说会保留主书版本，DLC 只追加新内容。")
            c1, c2 = st.columns([1.3, 1.0])
            with c1:
                publish_clicked = st.button("发布" + ("DLC 世界书" if kind == "dlc" else "世界书"),
                                            key=prefix + "publish", type="primary", use_container_width=True)
            with c2:
                discard = st.button("放弃草稿", key=prefix + "discard", use_container_width=True)
            if discard:
                SS["crt_draft"] = None
                st.rerun()
            if publish_clicked:
                name = str(SS.get(prefix + "name") or "").strip()
                background = str(SS.get(prefix + "background") or "").strip()
                if not name or not background:
                    st.warning("世界书名称和背景是必填的。")
                elif kind == "dlc" and not parent:
                    st.warning("DLC 需要选一本父世界书。")
                else:
                    raw = {
                        "name": name, "background": background,
                        "rules": str(SS.get(prefix + "rules") or ""),
                        "locations": str(SS.get(prefix + "locations") or ""),
                        "legends": str(SS.get(prefix + "legends") or ""),
                        "map": ({"mode": "text", "text": str(SS.get(prefix + "map") or "")}
                                if str(SS.get(prefix + "map") or "").strip() else {}),
                        "dlc_parent": parent if kind == "dlc" else "",
                    }
                    try:
                        with st.spinner("正在通读并发布…"):
                            item, wid = _v2_publish_world(raw, author, dlc_parent=parent if kind == "dlc" else "")
                    except Exception as exc:  # noqa: BLE001
                        st.error("发布失败：" + str(exc))
                    else:
                        SS["crt_draft"] = None
                        SS["_flash"] = "已发布《" + str(item.get("title") or name) + "》。"
                        go("world", w=wid)

        elif kind == "script":
            st.text_input("剧本名", value=str(fields.get("title") or ""), max_chars=40, key=prefix + "title")
            st.text_area("梗概", value=str(fields.get("pitch") or ""), height=80, key=prefix + "pitch")
            st.text_area("三幕（每行一幕：地点|发生什么）",
                         value="\n".join(str(x) for x in (fields.get("scenes") or [])),
                         height=130, key=prefix + "scenes")
            st.text_area("钩子（每行一条）", value="\n".join(str(x) for x in (fields.get("hooks") or [])),
                         height=90, key=prefix + "hooks")
            c1, c2, c3, c4 = st.columns([1.3, 1.0, 1.0, 1.0])
            with c1:
                st.text_input("报酬", value=str(fields.get("reward") or ""), max_chars=80, key=prefix + "reward")
            with c2:
                st.text_input("等级", value=str(fields.get("level") or "1–3 级"), max_chars=12, key=prefix + "level")
            with c3:
                st.text_input("人数", value=str(fields.get("players") or "1–4 人"), max_chars=12, key=prefix + "players")
            with c4:
                st.text_input("时长", value=str(fields.get("length") or "2 次聚会"), max_chars=12, key=prefix + "length")
            st.markdown('<div class="kicker" style="margin-top:6px">剧本权限</div>', unsafe_allow_html=True)
            perms = fields.get("permissions") or {}
            perm_values: dict[str, bool] = {}
            for pkey, pname, pdesc in sm.PERMISSION_LABELS:
                perm_values[pkey] = st.checkbox(pname + " · " + pdesc,
                                                value=bool(perms.get(pkey, sm.DEFAULT_PERMISSIONS.get(pkey, True))),
                                                key=prefix + "perm_" + pkey)
            dlc_opts = [w["id"] for w in cv.dlc_worlds_for(parent)] if parent else []
            st.multiselect("兼容的 DLC 世界书（可选）", dlc_opts,
                           default=[x for x in (fields.get("dlc_worlds") or []) if x in dlc_opts],
                           format_func=lambda x: wc.WORLD_INDEX.get(x, {}).get("name", x),
                           key=prefix + "dlc_worlds")
            check_ai = st.checkbox("保存前校验剧本（有 Key 时用 AI，否则本地检查）",
                                   value=False, key=prefix + "ai_check")
            c1, c2 = st.columns([1.3, 1.0])
            with c1:
                save_clicked = st.button("保存剧本", key=prefix + "publish", type="primary", use_container_width=True)
            with c2:
                discard = st.button("放弃草稿", key=prefix + "discard", use_container_width=True)
            if discard:
                SS["crt_draft"] = None
                st.rerun()
            if save_clicked:
                title = str(SS.get(prefix + "title") or "").strip()
                scenes = _lines(str(SS.get(prefix + "scenes") or ""))
                if not title:
                    st.warning("剧本还需要一个标题。")
                elif not scenes and not str(SS.get(prefix + "pitch") or "").strip():
                    st.warning("剧本至少要有梗概或三幕。")
                else:
                    data = {
                        "title": title,
                        "pitch": str(SS.get(prefix + "pitch") or ""),
                        "scenes": scenes,
                        "hooks": _lines(str(SS.get(prefix + "hooks") or "")),
                        "reward": str(SS.get(prefix + "reward") or ""),
                        "level": str(SS.get(prefix + "level") or "1–3 级"),
                        "players": str(SS.get(prefix + "players") or "1–4 人"),
                        "length": str(SS.get(prefix + "length") or "2 次聚会"),
                        "permissions": perm_values,
                        "dlc_worlds": list(SS.get(prefix + "dlc_worlds") or []),
                    }
                    data["ai_check"] = _v2_script_check(data, _connector(), bool(SS.get(prefix + "ai_check")))
                    try:
                        row = sm.add_script(parent, data, author)
                    except Exception as exc:  # noqa: BLE001
                        st.error("保存失败：" + str(exc))
                    else:
                        SS["crt_draft"] = None
                        SS["_flash"] = "已保存剧本《" + str(row.get("title") or title) + "》。"
                        go("world", w=parent)

        else:
            stats = fields.get("stats") or {}
            st.text_input("角色名", value=str(fields.get("name") or ""), max_chars=12, key=prefix + "name")
            st.text_input("身份", value=str(fields.get("role") or "旅人"), max_chars=12, key=prefix + "role")
            st.text_input("一句话", value=str(fields.get("line") or ""), max_chars=40, key=prefix + "line")
            c1, c2, c3 = st.columns(3)
            with c1:
                st.number_input("体质", 1, 10, value=int(stats.get("体质", 6)), key=prefix + "v1")
            with c2:
                st.number_input("理智", 1, 10, value=int(stats.get("理智", 6)), key=prefix + "v2")
            with c3:
                st.number_input("声望", 1, 10, value=int(stats.get("声望", 4)), key=prefix + "v3")
            st.text_input("装备（逗号分隔）", value="，".join(str(x) for x in (fields.get("gear") or [])),
                          max_chars=80, key=prefix + "gear")
            palette_names = [x["name"] for x in wc.PALETTE]
            cur_color = next((x["name"] for x in wc.PALETTE
                              if x.get("hex") == fields.get("color")), palette_names[0] if palette_names else "")
            color_name = st.selectbox("颜色", palette_names, index=palette_names.index(cur_color) if cur_color in palette_names else 0,
                                      key=prefix + "color")
            world_opts = [""] + [w["id"] for w in wc.WORLDS]
            if SS.get(prefix + "world") not in world_opts:
                SS[prefix + "world"] = parent if parent in world_opts else ""
            wid = st.selectbox("属于哪本世界书（可选）", world_opts, key=prefix + "world",
                               format_func=lambda x: wc.WORLD_INDEX[x]["name"] if x else "通用")
            c1, c2 = st.columns([1.3, 1.0])
            with c1:
                publish_clicked = st.button("发布角色", key=prefix + "publish", type="primary", use_container_width=True)
            with c2:
                discard = st.button("放弃草稿", key=prefix + "discard", use_container_width=True)
            if discard:
                SS["crt_draft"] = None
                st.rerun()
            if publish_clicked:
                name = str(SS.get(prefix + "name") or "").strip()
                if not name:
                    st.warning("先给角色一个名字。")
                else:
                    gear_text = str(SS.get(prefix + "gear") or "").replace("，", ",")
                    data = {
                        "name": name, "role": str(SS.get(prefix + "role") or "旅人").strip(),
                        "line": str(SS.get(prefix + "line") or "").strip(),
                        "quote": str(SS.get(prefix + "line") or "").strip(),
                        "stats": {"体质": int(SS.get(prefix + "v1") or 6), "理智": int(SS.get(prefix + "v2") or 6),
                                  "声望": int(SS.get(prefix + "v3") or 4)},
                        "gear": [x.strip() for x in gear_text.split(",") if x.strip()],
                        "color": next((x["hex"] for x in wc.PALETTE if x["name"] == SS.get(prefix + "color")), "#D95A45"),
                    }
                    try:
                        item = _forge_publish_character(data, author, str(SS.get(prefix + "world") or ""))
                    except Exception as exc:  # noqa: BLE001
                        st.error("发布失败：" + str(exc))
                    else:
                        SS["crt_draft"] = None
                        SS["_flash"] = "已发布角色「" + name + "」。"
                        go("chars")

    section("MY PUBLISHED / 我发布的")
    items = cm.load()
    scripts = sm.all_scripts()
    if not items and not scripts:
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
    for row in scripts:
        with st.expander("剧本 · " + str(row.get("title") or "未命名") + " · " +
                         str(wc.WORLD_INDEX.get(row.get("world", ""), {}).get("name", row.get("world", ""))) +
                         " · " + str(row.get("created_at") or "")):
            st.markdown('<div class="sub">作者：' + esc(row.get("author") or "无名旅人") +
                        ' · ID：' + esc(row.get("id") or "") + '</div>', unsafe_allow_html=True)
            if st.button("删除这个剧本", key="del-script-" + str(row.get("id"))):
                sm.delete_script(str(row.get("id")))
                SS._flash = "已删除剧本「" + str(row.get("title") or "") + "」。"
                st.rerun()


# =====================================================================
# 五、我
# =====================================================================
def _export_data_bytes() -> bytes:
    """把 worlds、community/items.json 与 profile.json 打成 zip，供备份或迁移。"""
    buf = io.BytesIO()
    base = Path(wc.DATA_ROOT) / "data"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in ("profile.json", "community/items.json", "scripts.json"):
            fp = base / rel
            if fp.exists() and fp.is_file():
                zf.write(fp, rel)
        for folder, arc in (("worlds", "worlds"), ("conversations", "conversations")):
            root = base / folder
            if root.exists():
                for fp in sorted(root.rglob("*")):
                    if fp.is_file() and "__pycache__" not in fp.parts:
                        zf.write(fp, arc + "/" + fp.relative_to(root).as_posix())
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
# 六、场景
# =====================================================================
QUICK = {}

# 内置世界已清空；QUICK 留给开发者放临时快捷句，正式流程全部走 quick_actions 的通用生成。


def quick_actions(wid: str, loc_id: str, e: wc.WorldEngine | None = None) -> list[str]:
    """场景里的快捷行动：优先用当前地点的打磨句，缺了就就地生成。

    旧版按世界写死，站在城门也会出现「把信压在桌上」。现在键到地点，
    社区世界从 NPC 与相邻地点生成，任何地方都有能接的起手式。
    """
    picked = QUICK.get(wid, {}).get(loc_id)
    if picked:
        return picked
    try:
        e = e or engine(wid)
        meta = e.meta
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
    known = _known_locations(e, loc_id)
    others = [x for x in known if x["id"] != loc_id]
    if others:
        out.append("去" + others[0]["name"])
    return out[:3]

_SPK = re.compile(r"^([^：:\s]{1,10})[：:]\s*(.+)$")


def chat_html(wid: str, loc_id: str, e: wc.WorldEngine | None = None, module_id: str = "") -> str:
    e = e or engine(wid)
    msgs = [m for m in e.messages() if (m.get("loc") or loc_id) == loc_id]
    me = profile()
    party = party_names(wid, e)
    party |= {s.split("·")[0] for s in list(party)}
    speakers = known_speakers(wid, e)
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
                color = npc_color(wid, who, e)
                rows.append(_bubble(who, color, said, side,
                                    "同行" if side == "right" else "NPC"))
            else:
                rows.append(_dm(line))
    if not rows:
        rows.append(_dm(wc.opening_line(e, loc_id, module_id or str(SS.get("module", "")))))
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
        ".wrap{padding:10px 12px 28px;display:flex;flex-direction:column;gap:18px;max-width:840px;margin:0 auto}\n"
        ".row{display:flex;gap:11px;align-items:flex-start}\n"
        ".row.right{flex-direction:row-reverse}\n"
        ".av{width:28px;height:28px;border-radius:50%;flex:0 0 28px;display:flex;align-items:center;justify-content:center;font-weight:600;font-size:11.5px;color:#FFF9EF;font-family:\"Noto Serif SC\",Georgia,serif;border:1px solid rgba(255,253,247,.75);box-shadow:0 0 0 1px rgba(176,138,79,.35)}\n"
        ".mw{max-width:80%;min-width:0}\n"
        ".who{display:flex;align-items:baseline;gap:7px;margin:0 1px 4px;color:#8B7A60;line-height:1}\n"
        ".row.right .who{justify-content:flex-end;text-align:right;margin-right:3px}\n"
        ".who b{font-family:\"Noto Serif SC\",Georgia,serif;font-size:12px;font-weight:600;letter-spacing:.08em;color:#5A4B36}\n"
        ".who span{font-family:\"Cinzel\",\"Cormorant Garamond\",serif;font-size:8px;font-weight:600;letter-spacing:.22em;color:#B08A4F;text-transform:uppercase}\n"
        ".bub{padding:3px 2px 7px;line-height:2.04;font-size:16.5px;letter-spacing:.02em;border:none;border-radius:0;background:none;box-shadow:none;color:#2E251A;white-space:pre-wrap;font-family:\"Noto Serif SC\",\"IM Fell English\",Georgia,serif;position:relative}\n"
        ".row.left .bub::before{content:\"“\";font-family:\"IM Fell English\",Georgia,serif;font-size:1.9em;line-height:0;color:var(--accent,#B08A4F);vertical-align:-.28em;margin-right:2px;opacity:.72}\n"
        ".row.left .bub::after{content:\"”\";font-family:\"IM Fell English\",Georgia,serif;font-size:1.9em;line-height:0;color:var(--accent,#B08A4F);vertical-align:-.28em;margin-left:2px;opacity:.72}\n"
        ".row.right .bub{border:none;border-bottom:1px solid rgba(201,89,66,.42);border-radius:0;background:none;box-shadow:none;color:#3A2A20;font-weight:600;text-align:right;padding:3px 0 7px}\n"
        ".dm{align-self:stretch;width:100%;max-width:none;text-align:left;margin:5px 0 3px;padding:14px 16px 16px 22px;border:none;border-left:3px double var(--coral,#C95942);background:linear-gradient(90deg,rgba(255,250,236,.72),rgba(255,250,236,0) 78%);color:#2E2419;font-family:\"Noto Serif SC\",\"IM Fell English\",Georgia,serif;font-size:17.5px;line-height:2.08;white-space:pre-wrap;letter-spacing:.025em;font-weight:500}\n"
        ".dm .h{display:inline-block;font-family:\"Cinzel\",\"Noto Serif SC\",serif;font-size:9px;letter-spacing:.3em;color:#FFF7E9;background:#8B3F2D;padding:3px 10px 3px 12px;margin-bottom:9px;text-transform:uppercase;line-height:1.5}\n"
        ".dm .h::before{content:\"✦ \";font-size:8px;letter-spacing:0;color:#F4D6A0;margin-right:5px}\n"
        ".dm .t{display:block}\n"
        ".dm .t::first-letter{font-family:\"Cormorant Garamond\",\"Noto Serif SC\",serif;font-size:3.05em;line-height:.86;float:left;padding:5px 8px 0 0;color:#9B3E2A;font-weight:700}\n"
        ".dice-wrap{display:flex;justify-content:center;padding:2px 0 4px}\n"
        ".dice-card{display:flex;align-items:center;gap:16px;padding:9px 22px 10px;border:none;border-top:1px solid rgba(176,138,79,.45);border-bottom:1px solid rgba(176,138,79,.45);border-radius:0;background:none;box-shadow:none}\n"
        ".dice-card.ok{border-color:rgba(90,150,120,.55)}\n"
        ".dice-card.fail{border-color:rgba(201,89,66,.55)}\n"
        ".dice-face{min-width:46px;height:auto;flex:0 0 auto;display:block;padding:0 16px 0 0;border:none;border-right:1px solid rgba(176,138,79,.4);border-radius:0;background:none;color:#8C5A27;font-family:\"Cormorant Garamond\",\"Cinzel\",serif;font-size:30px;font-weight:700;line-height:1.1;text-align:center}\n"
        ".dice-card.ok .dice-face{color:#3E7A5C;border-color:rgba(90,150,120,.55)}\n"
        ".dice-card.fail .dice-face{color:#B3452F;border-color:rgba(201,89,66,.55)}\n"
        ".dice-body{display:flex;flex-direction:column;gap:2px}\n"
        ".dice-title{font-family:\"Cinzel\",\"Noto Serif SC\",serif;font-size:8.5px;letter-spacing:.2em;color:#B08A4F;text-transform:uppercase}\n"
        ".dice-math{font-family:\"Noto Serif SC\",Georgia,serif;font-size:12px;color:#4B3E2D}\n"
        ".dice-badge{font-family:\"Noto Serif SC\",serif;font-size:12px;font-weight:600;color:#3E7A5C}\n"
        ".dice-card.fail .dice-badge{color:#B3452F}\n"
        ".sysline{display:flex;justify-content:center}\n"
        ".sysline span{padding:2px 12px;border:none;border-radius:0;background:none;color:#9A4A37;font-family:\"Cinzel\",\"Noto Serif SC\",serif;font-size:11px;letter-spacing:.07em}\n"
        ".sysline span::before{content:\"— \";color:rgba(176,138,79,.7)}\n"
        ".sysline span::after{content:\" —\";color:rgba(176,138,79,.7)}\n"
        ".row.last,.dice-wrap.last,.dm.last,.sysline.last{animation:msgIn .45s cubic-bezier(.2,.8,.2,1) both}\n"
        "@keyframes msgIn{from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:translateY(0)}}\n"
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}\n"
    )
    return ('<!doctype html><html><head><meta charset="utf-8"><style>' + css +
            '</style></head><body><div class="wrap">' + body +
            '</div><script>(function(){var w=document.querySelector(".wrap");if(!w)return;'
            'var k=w.children;var last=k[k.length-1];if(!last)return;last.classList.add("last");'
            'var dm=document.querySelectorAll(".dm");var anchor=dm.length?dm[dm.length-1]:last;'
            'var bot=document.documentElement.scrollHeight;var room=bot-anchor.offsetTop;'
            'if(room<=window.innerHeight){window.scrollTo(0,Math.max(0,anchor.offsetTop-10));}'
            'else{window.scrollTo(0,bot);}})();</script></body></html>')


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


def scene_banner(wid: str, loc_id: str, e: wc.WorldEngine | None = None,
                 record: dict | None = None) -> None:
    e = e or engine(wid)
    w = e.meta
    loc = next((x for x in e.locations() if x["id"] == loc_id), e.locations()[0])
    msgs = e.messages()
    rnd = sum(1 for m in msgs if m.get("role") == "user") + 1
    _pov = wc.pov_of(w)
    _self = "我" if _pov == "first" else ("你" if _pov in ("second", "ttrpg") else e.protagonist_name())
    here = "、".join([n["name"] for n in e.npcs() if n.get("name")] + [_self])
    tags = ['<span class="tag">第 ' + str(rnd) + ' 回合</span>']
    if e.time_label():
        tags.append('<span class="tag">' + esc(e.time_label()) + '</span>')
    titles = [str(x.get("title") or "") for x in e.scripts() if x.get("title")]
    if titles:
        tags.append('<span class="tag">剧本：' + esc("、".join(titles)) + '</span>')
    if w.get("dlc_names"):
        tags.append('<span class="tag">DLC：' + esc("、".join(str(x) for x in w["dlc_names"])) + '</span>')
    tags.append('<span class="tag">在场：' + esc(here) + '</span>')
    tags.append('<span class="tag">SPACE ' + wid + '/' + loc_id + '</span>')
    st.markdown('<div class="banner scene">'
                '<div class="meta">LOC / ' + wid.upper() + ' · ' + loc_id.upper() + '</div>'
                '<div class="txt"><div class="kicker">' + esc(str(w.get("name") or "")) + '</div>'
                '<h2>' + _type_chars(loc["name"], .1, .065) + '</h2>'
                '<div class="sub">' + esc(loc["desc"]) + '</div>'
                '<div class="tags" style="margin-top:6px">' + "".join(tags) + '</div></div></div>',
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


MAP_NODE_COLORS = {
    "location": "#C95942", "town": "#C95942", "landmark": "#B08A4F",
    "terrain": "#8FA27A", "water": "#6F9DB0", "faction": "#B79CF0",
    "region": "#C8A36A", "waypoint": "#8C7BD8", "unknown": "#B8B0A0",
}


def _map_layers(e: wc.WorldEngine) -> list[dict]:
    data = e.map_data()
    layers = data.get("layers") or []
    if layers:
        return layers
    nodes = data.get("nodes") or {}
    locs = {x["id"]: x for x in e.locations()}
    fallback_nodes = []
    for nid, xy in nodes.items():
        loc = locs.get(nid) or {}
        fallback_nodes.append({"id": "n-" + str(nid), "name": loc.get("name") or nid,
                               "kind": "location", "x": float(xy[0]), "y": float(xy[1]),
                               "loc_id": str(nid)})
    edges = [{"from": "n-" + str(a), "to": "n-" + str(b), "kind": "route"}
             for a, b in (data.get("links") or []) if a in nodes and b in nodes]
    return [{"id": "terrain", "kind": "terrain", "name": "地点图",
             "nodes": fallback_nodes, "edges": edges, "annotations": []}]


def map_svg(e: wc.WorldEngine, loc_id: str = "", layer_id: str = "") -> str:
    """多层向量节点图：地形/气候/政区/路线/自定义，未探明节点压低显示。"""
    data = e.map_data()
    layers = _map_layers(e)
    layer = next((x for x in layers if x.get("id") == layer_id), layers[0])
    nodes = {n["id"]: n for n in (layer.get("nodes") or [])}
    discovered = set(str(x) for x in (data.get("discovered") or []))
    known = set(discovered)
    if loc_id:
        known |= {nid for nid, n in nodes.items() if str(n.get("loc_id") or "") == str(loc_id)}
    # 当前地点的相邻节点也显示出来，避免玩家一进场只看到自己一个点
    if loc_id and discovered:
        for nid, n in nodes.items():
            if str(n.get("loc_id") or "") == str(loc_id):
                for ed in layer.get("edges") or []:
                    if ed.get("from") == nid or ed.get("to") == nid:
                        known.add(ed.get("from"))
                        known.add(ed.get("to"))
    wid = re.sub(r"[^A-Za-z0-9_-]", "", str(e.meta.get("id") or "world"))[:24]
    gid = "mapg-" + wid + "-" + str(layer.get("id") or "x")
    out = ['<svg class="wmap map-vector" viewBox="0 0 100 76" role="img" aria-label="世界地图 · ' +
           esc(str(layer.get("name") or "地图")) + '" preserveAspectRatio="xMidYMid meet">']
    out.append('<defs><linearGradient id="' + gid + '" x1="0" y1="0" x2="0" y2="1">'
               '<stop offset="0" stop-color="#FBF4E4"/><stop offset="1" stop-color="#EFE3CB"/>'
               '</linearGradient></defs>')
    out.append('<rect width="100" height="76" fill="url(#' + gid + ')"/>')
    # 细网格，让节点图读起来像一张测绘图
    for gx in range(10, 100, 10):
        out.append('<line x1="' + str(gx) + '" y1="0" x2="' + str(gx) + '" y2="76" stroke="#B08A4F" stroke-width=".12" opacity=".16"/>')
    for gy in range(10, 76, 10):
        out.append('<line x1="0" y1="' + str(gy) + '" x2="100" y2="' + str(gy) + '" stroke="#B08A4F" stroke-width=".12" opacity=".16"/>')
    for ed in layer.get("edges") or []:
        a, b = ed.get("from"), ed.get("to")
        if a not in nodes or b not in nodes:
            continue
        na, nb = nodes[a], nodes[b]
        x1, y1 = float(na["x"]), float(na["y"]) * 0.72 + 4
        x2, y2 = float(nb["x"]), float(nb["y"]) * 0.72 + 4
        both = a in known and b in known
        out.append('<line x1="' + str(round(x1, 2)) + '" y1="' + str(round(y1, 2)) +
                   '" x2="' + str(round(x2, 2)) + '" y2="' + str(round(y2, 2)) +
                   '" stroke="' + ("#C95942" if both else "#B8A88E") +
                   '" stroke-width="' + ("0.42" if both else "0.26") +
                   '" stroke-dasharray="' + ("" if both else "1.4 1.6") +
                   '" opacity="' + ("0.7" if both else "0.35") + '"/>')
    for i, (nid, n) in enumerate(nodes.items()):
        x, y = float(n["x"]), float(n["y"]) * 0.72 + 4
        cur = str(n.get("loc_id") or "") == str(loc_id) and bool(loc_id)
        is_known = nid in known
        color = MAP_NODE_COLORS.get(str(n.get("kind") or "unknown"), "#B08A4F")
        r = 2.2 if cur else (1.55 if is_known else 1.05)
        out.append('<circle cx="' + str(round(x, 2)) + '" cy="' + str(round(y, 2)) + '" r="' + str(r) +
                   '" fill="' + color + '" stroke="#FFFDF7" stroke-width=".35" opacity="' +
                   ("1" if is_known else "0.32") + '"/>')
        if cur:
            out.append('<circle cx="' + str(round(x, 2)) + '" cy="' + str(round(y, 2)) +
                       '" r="3.4" fill="none" stroke="#E4775E" stroke-width=".45" opacity=".85"/>')
        if is_known and (n.get("kind") not in ("terrain", "water") or i % 2 == 0):
            anchor = "end" if x > 78 else "start"
            lx = x - 2.3 if x > 78 else x + 2.3
            ly = y + (1.25 if i % 2 == 0 else -1.15)
            out.append('<text x="' + str(round(lx, 2)) + '" y="' + str(round(ly, 2)) +
                       '" text-anchor="' + anchor + '" font-size="2.15" fill="' +
                       ("#C95942" if cur else "#4A4134") + '">' + esc(str(n.get("label") or n.get("name") or nid)) + '</text>')
    for ann in layer.get("annotations") or []:
        out.append('<text x="' + str(round(float(ann.get("x", 6)), 2)) + '" y="' +
                   str(round(float(ann.get("y", 8)) * 0.72 + 4, 2)) +
                   '" font-size="1.9" fill="#8B7A60" letter-spacing=".12">' + esc(str(ann.get("text") or "")) + '</text>')
    out.append('<g opacity=".85"><path d="M93,9 L91.5,14 L93,13 L94.5,14 Z" fill="#C95942"/>'
               '<text x="93" y="6.5" font-size="1.9" text-anchor="middle" fill="#C95942">N</text></g>')
    cap = str(layer.get("caption") or data.get("caption") or "")[:120]
    if cap:
        out.append('<text x="4" y="73" class="cap">' + esc(cap) + '</text>')
    out.append('</svg>')
    return "".join(out)


def map_view(e: wc.WorldEngine, loc_id: str, layer_id: str = "") -> str:
    """作者附了图片/文字地图时优先显示；否则显示分层节点图。"""
    data = e.map_data()
    return _custom_map_html(data) or map_svg(e, loc_id, layer_id)


def _map_layer_picker(e: wc.WorldEngine, loc_id: str, key: str, *, show_author: bool = True) -> None:
    data = e.map_data()
    author = _custom_map_html(data) if show_author else ""
    if author:
        st.markdown(author, unsafe_allow_html=True)
        st.caption("作者地图只作地理参考；下面的分层节点图会随探索逐步解锁。")
    layers = _map_layers(e)
    ids = [str(x.get("id") or "terrain") for x in layers]
    names = {str(x.get("id") or "terrain"): str(x.get("name") or "地图") for x in layers}
    layer_id = st.radio("地图图层", ids, horizontal=True, label_visibility="collapsed",
                        format_func=lambda x: names.get(x, x), key=key)
    st.markdown(map_svg(e, loc_id, layer_id), unsafe_allow_html=True)
    known = len(set(e.map_data().get("discovered") or []))
    total = len({n.get("id") for layer in layers for n in (layer.get("nodes") or [])})
    legend = "".join('<span><i style="background:' + color + '"></i>' + esc(wm.NODE_KIND_LABELS.get(kind, kind)) + '</span>'
                     for kind, color in (("location", "#C95942"), ("terrain", "#8FA27A"),
                                         ("water", "#6F9DB0"), ("faction", "#B79CF0"),
                                         ("waypoint", "#8C7BD8")))
    st.markdown('<div class="map-legend">' + legend + '<span>已解锁 ' + str(known) +
                ' / ' + str(total) + ' 个节点</span></div>', unsafe_allow_html=True)


def _world_map_widget(wid: str, w: dict) -> None:
    e = engine(wid)
    loc_id = ""
    real = wc.locations_without_placeholder(w)
    if real:
        loc_id = str(real[0].get("id") or "")
    if loc_id:
        try:
            e.ensure_map_for(loc_id)
        except Exception:  # noqa: BLE001 - 地图解锁失败不影响阅读
            pass
    _map_layer_picker(e, loc_id, "maplayer-" + wid)
    st.caption("世界书给的是全局多层节点图；进入具体对话后，地图会按你走过、提过的地方继续解锁。")


def map_panel(e: wc.WorldEngine, loc_id: str) -> None:
    if not e.plugin_enabled("map"):
        return
    here = next((x["name"] for x in e.locations() if x["id"] == loc_id), "")
    with st.expander("地图 / WORLD MAP · " + here, expanded=False):
        _map_layer_picker(e, loc_id, "map-panel-" + str(e.meta.get("id")) + "-" + loc_id)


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


def _known_locations(e: wc.WorldEngine, loc_id: str = "") -> list[dict]:
    """地图上已经点亮（探索或打听出来）的地点；当前所在地永远可见。"""
    try:
        data = e.map_data() or {}
        discovered = set(data.get("discovered") or [])
        graph = wm.travel_graph(e.meta)
        loc_ids = {str(n.get("loc_id")) for nid, n in graph["nodes"].items()
                   if nid in discovered and n.get("loc_id")}
    except Exception:  # noqa: BLE001 - 地图模块异常时退回只剩当前地点
        loc_ids = set()
    if loc_id:
        loc_ids.add(str(loc_id))
    return [l for l in e.locations() if str(l["id"]) in loc_ids]


def scene_map_popover(e: wc.WorldEngine, loc_id: str) -> None:
    wid = str(e.meta.get("id"))
    with st.popover("地图 / MAP", use_container_width=True):
        _map_layer_picker(e, loc_id, "map-pop-" + wid + "-" + loc_id)
        st.markdown('<div class="kicker" style="margin:8px 0 6px">移动 / TRAVEL</div>', unsafe_allow_html=True)
        known = [l for l in _known_locations(e, loc_id) if l["id"] != loc_id]
        if known:
            st.caption("只能前往地图上已经点亮的地点。走完路径需要回合；点亮新地点要靠探索或向人打听。")
            cols = st.columns(2)
            for i, loc in enumerate(known):
                with cols[i % 2]:
                    if st.button("→ " + loc["name"], key="mg-" + wid + "-" + loc["id"],
                                 use_container_width=True):
                        SS["_travel_to"] = str(loc["name"])
                        st.rerun()
        else:
            st.caption("地图上还没有其他被点亮的地点。先在四周看看、向人打听，或沿线索追下去；知道地名后它才会出现在这里。")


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
    if e.player_state().get("downed"):
        if st.button("休整 · 体质 +3 / 理智 +1", key="rest-" + str(w.get("id")), use_container_width=True):
            e.rest(loc_id)
            st.rerun()
    comps = e.party()
    with box("party", "队伍", "同行" if comps else "独行"):
        if comps:
            for c in comps:
                st.markdown('<div style="display:flex;gap:8px;align-items:center;margin-bottom:7px">'
                            '<div class="av" style="background:' + str(c.get("color") or c.get("accent") or "#8B3A2E") + ';width:26px;height:26px;'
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
    st.caption("物品只能从剧情里获得：你在场景中捡到、拿到或剧本奖励的东西才会记在这里，不能手动添加。")


def _scene_script_panel(e: wc.WorldEngine, w: dict, script_id: str) -> None:
    scripts = e.scripts()
    active = next((m for m in scripts if m.get("id") == script_id), None) or (scripts[0] if scripts else None)
    st.markdown('<div class="scene-panel-head"><div class="kicker">SCRIPTS / 剧本</div><div class="sub">'
                + ("当前已启用 " + str(len(scripts)) + " 个剧本" if scripts else "本场没有启用剧本")
                + '</div></div>', unsafe_allow_html=True)
    if not scripts:
        st.markdown('<div class="empty">本场对话没有带剧本。你仍然可以自由行动，旁白会按世界书回应。'
                    '想带剧本，回对话页新建一场，或在世界书详情右栏写一个。</div>', unsafe_allow_html=True)
        if st.button("回对话页新建", key="sc-script-new", use_container_width=True):
            go("dialogue")
        return
    for m in scripts:
        scenes = list(m.get("scenes") or [])
        hooks = list(m.get("hooks") or [])
        meta = " · ".join(x for x in [m.get("level", ""), m.get("players", ""),
                                      m.get("length", "")] if x)
        acts = "".join('<div class="act-row"><b>第 ' + str(i) + ' 幕</b><span>' + esc(s) +
                       '</span></div>' for i, s in enumerate(scenes, start=1))
        hook_html = ('<div class="mod-sub">HOOKS / 钩子</div><ul class="hook-list">' +
                     "".join('<li>' + esc(h) + '</li>' for h in hooks) + '</ul>') if hooks else ""
        reward = ('<div class="reward-line"><b>报酬：</b>' + esc(m.get("reward", "")) + '</div>')             if m.get("reward") else ""
        star = '<span class="chip">当前</span>' if active and m.get("id") == active.get("id") else ""
        st.markdown('<div class="mod-panel"><div class="kicker">' + star + ' SCRIPT / 剧本</div>'
                    '<h3>《' + esc(m.get("title", "")) + '》</h3>'
                    '<div class="mod-meta">' + esc(meta) + '</div>'
                    '<div class="mod-pitch">' + esc(m.get("pitch", "")) + '</div>' +
                    acts + hook_html + reward +
                    '<div class="perm-line">' + esc(sm.permissions_brief(m)) + '</div></div>',
                    unsafe_allow_html=True)
    st.caption("剧本只提供三幕、钩子与权限范围；它不替玩家做决定，也不锁死结局。")


def scene_detail_popover(wid: str, loc_id: str, e: wc.WorldEngine, p: dict,
                         sheet: dict, mod_id: str, cid: str = "") -> None:
    with st.popover("设定", use_container_width=True):
        st.caption("角色与入场检查、插件开关、重开都在这里；记忆与剧本在左侧。")
        tabs = st.tabs(["角色", "插件", "重开"])
        with tabs[0]:
            st.markdown('<div class="kicker">SHEET</div>', unsafe_allow_html=True)
            for k, v in sheet.items():
                st.markdown('<div class="meter"><div class="k"><span>' + esc(k) + '</span><span>' +
                            str(v) + ' / 10</span></div><div class="bar"><i style="width:' +
                            str(min(100, int(v) * 10)) + '%"></i></div></div>', unsafe_allow_html=True)
            st.caption("属性只会因剧情里的检定结果、受伤与休整而改变，不能在这里手动加点。")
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
            st.caption("插件只改变呈现方式与规则口径。世界设定属于世界书，进入对话后只读；想改设定，请到世界书页面修订。")
        with tabs[2]:
            st.markdown('<div style="font-size:.84rem;line-height:1.75;color:var(--dim)">'
                        '这会把本世界的对话、事件、记忆、物品与角色面板全部清空，只保留世界书本身。'
                        '清空前会自动备份。</div>', unsafe_allow_html=True)
            arm = st.checkbox("我确认要重开", key="reset-arm-" + wid)
            if st.button("重新开始这场对话", key="reset-yes", disabled=not arm, use_container_width=True):
                backup = e.reset()
                if cid:
                    SS.engines.pop("conv-" + cid, None)
                    rec = cv.load_conversation(cid)
                    if rec:
                        rec["loc_id"] = ""
                        cv.save_conversation(rec)
                else:
                    SS.engines["eng-" + wid] = wc.WorldEngine(wid)
                SS._flash = "已重开。旧存档先备份在：" + str(backup)
                st.rerun()



# =====================================================================
# 七、对话场景四栏（角色状态/队伍 · 时间/日志 · 对话框/输入栏 · 地图/选项投骰）
# =====================================================================
_COMBAT_STRONG = re.compile(r"(攻击|拔剑|拔刀|挥剑|挥刀|砍|劈|刺向|开枪|开火|战斗|搏斗|厮杀|迎战|还击|格挡|动手|杀人|杀死|伏击|下毒|偷袭)")
_COMBAT_WORDS = re.compile(r"(攻击|拔剑|拔刀|挥剑|挥刀|砍|劈|刺向|开枪|开火|战斗|搏斗|厮杀|迎战|还击|格挡|动手|杀人|杀死|伏击|下毒|偷袭|血|受伤|伤口|倒地|尸|枪声|刀光)")


def _opts_key(cid: str, loc_id: str, tick) -> str:
    return str(cid) + "|" + str(loc_id) + "|" + str(tick)


def _scene_in_combat(e: wc.WorldEngine, loc_id: str) -> bool:
    """最近三次玩家行动里出现交手动词，即视为战斗中（日志自动切战斗频道）。"""
    msgs = [m for m in e.messages() if (m.get("loc") or loc_id) == loc_id and m.get("role") == "user"]
    return any(_COMBAT_STRONG.search(str(m.get("content") or "")) for m in msgs[-3:])


def _scene_log_html(e: wc.WorldEngine, p: dict, loc_id: str, limit: int = 8) -> str:
    msgs = [m for m in e.messages() if (m.get("loc") or loc_id) == loc_id]
    combat = _scene_in_combat(e, loc_id)
    entries = []
    for m in msgs:
        role = m.get("role")
        content = str(m.get("content") or "").strip()
        if not content and role != "dice":
            continue
        if role == "user":
            if combat and not _COMBAT_STRONG.search(content):
                continue
            rows = content.splitlines() or [content]
            text = "你：" + " ".join(x.strip() for x in rows if x.strip())
            tag = "你"
        elif role == "dice" and isinstance(m.get("check"), dict):
            c = m["check"]
            rolls = c.get("rolls") or [c.get("roll")]
            extra = ""
            if len(rolls) > 1:
                extra = "（" + "/".join(str(x) for x in rolls) + " " + ("取高" if c.get("mode") == "advantage" else "取低") + "）"
            text = ("d20 " + str(c.get("roll")) + extra + " + " + str(c.get("mod")) + " = " +
                    str(c.get("total")) + " · 难度 " + str(c.get("dc")) + " · " +
                    ("成功" if c.get("ok") else "失败"))
            tag = "检定"
        elif role == "system":
            text = content
            tag = "系统"
        elif role == "dm":
            if combat and not _COMBAT_WORDS.search(content):
                continue
            text = content
            tag = "旁白"
        else:
            continue
        text = re.sub(r"\s+", " ", text)
        maxlen = 66 if combat else 88
        if len(text) > maxlen:
            text = text[:maxlen] + "…"
        entries.append((tag, text))
    rows = entries[-limit:]
    if not rows:
        return '<div class="sf-empty">还没有发生什么。说一句话，或者做一个动作。</div>'
    out = ['<div class="sf-log' + (' combat' if combat else '') + '">']
    for tag, text in reversed(rows):
        out.append('<div class="sf-log-row"><span class="sf-log-tag">' + esc(tag) + '</span><span>' +
                   esc(text) + '</span></div>')
    out.append('</div>')
    return "".join(out)


def _scene_status_box(e: wc.WorldEngine, p: dict, sheet: dict, w: dict, loc_id: str) -> None:
    state = e.player_state()
    st.markdown(
        '<div class="sf-head"><span class="kicker">CHARACTER / 角色状态</span>'
        '<span class="sf-sub">玩家</span></div>'
        '<div class="sf-who"><div class="av" style="background:' + esc(p["color"]) + '">' +
        esc(p["name"][:1]) + '</div><div><b>' + esc(p["name"]) + '</b><span>' +
        esc(str(w.get("name") or "")) + ' · 现场</span></div></div>',
        unsafe_allow_html=True)
    meters = ""
    for k, v in sheet.items():
        try:
            pct = max(0, min(100, int(v) * 10))
        except (TypeError, ValueError):
            pct = 0
        meters += ('<div class="sf-meter"><span class="k">' + esc(str(k)) + '</span><span class="v">' +
                   str(v) + ' / 10</span><span class="bar"><i style="width:' + str(pct) + '%"></i></span></div>')
    if state.get("downed"):
        state_html = '<div class="sf-down">你倒下了：体质归零。只有倒下后才能休整。</div>'
    else:
        state_html = '<div class="sf-state">状态：正常 · 只能从剧情里获得物品与成长</div>'
    st.markdown(meters + state_html, unsafe_allow_html=True)
    if state.get("downed"):
        if st.button("休整 · 体质 +3 / 理智 +1", key="rest-" + str(w.get("id")), use_container_width=True):
            e.rest(loc_id)
            st.rerun()
    items = e.inventory()
    inv_html = "".join('<div class="sf-inv"><b>' + esc(str(it.get("name") or "")) + '</b><span>×' +
                       str(it.get("qty", 1)) + '</span></div>' for it in items)
    if not inv_html:
        inv_html = '<div class="sf-empty">还空着。捡到东西会记在这里。</div>'
    st.markdown('<div class="sf-sec"><div class="sf-lab">物品 / INVENTORY</div>' + inv_html + '</div>',
                unsafe_allow_html=True)
    comps = e.party()
    if comps:
        party_html = "".join(
            '<div class="sf-party"><span class="sf-dot" style="background:' +
            esc(str(c.get("color") or c.get("accent") or "#8B3A2E")) + '">' +
            esc(str(c.get("name") or "?")[:1]) + '</span><div><b>' + esc(str(c.get("name") or "")) +
            '</b><span>' + esc(str(c.get("role") or "")) + '</span></div></div>' for c in comps)
    else:
        party_html = '<div class="sf-empty">目前独行。同行会在剧情里加入。</div>'
    st.markdown('<div class="sf-sec"><div class="sf-lab">队伍 / PARTY</div>' + party_html + '</div>',
                unsafe_allow_html=True)
    players = e.players()
    if players:
        pl_html = "".join(
            '<div class="sf-party"><span class="sf-dot" style="background:#8c7bd8">' +
            esc(str(c.get("name") or "?")[:1]) + '</span><div><b>' + esc(str(c.get("name") or "")) +
            '</b><span>真人玩家</span></div></div>' for c in players)
        st.markdown('<div class="sf-sec"><div class="sf-lab">其他玩家 / PLAYERS</div>' + pl_html + '</div>',
                    unsafe_allow_html=True)


def _scene_log_panel(e: wc.WorldEngine, p: dict, loc_id: str) -> None:
    combat = _scene_in_combat(e, loc_id)
    st.markdown('<div class="sf-head"><span class="kicker">TIME / 时间与日志</span><span class="sf-sub">' +
                ('战斗日志' if combat else '日常日志') + '</span></div>', unsafe_allow_html=True)
    st.markdown('<div class="sf-time">' + esc(e.time_label() or "时间未定") +
                '<span class="sf-mode' + (' combat' if combat else '') + '">' +
                ('战斗' if combat else '日常') + '</span></div>', unsafe_allow_html=True)
    st.markdown(_scene_log_html(e, p, loc_id), unsafe_allow_html=True)


def _scene_map_widget(e: wc.WorldEngine, loc_id: str, cid: str) -> None:
    st.markdown('<div class="sf-head"><span class="kicker">MAP / 地图</span><span class="sf-sub">探索点亮</span></div>',
                unsafe_allow_html=True)
    if not e.plugin_enabled("map"):
        st.markdown('<div class="sf-empty">地图插件已关闭。可在下方「设定」里重新开启。</div>', unsafe_allow_html=True)
        return
    data = e.map_data()
    author = _custom_map_html(data)
    if author:
        st.markdown(author, unsafe_allow_html=True)
    layers = _map_layers(e)
    ids = [str(x.get("id") or "terrain") for x in layers]
    names = {str(x.get("id") or "terrain"): str(x.get("name") or "地图") for x in layers}
    if not ids:
        st.markdown('<div class="sf-empty">这本世界书还没有可画的地点。</div>', unsafe_allow_html=True)
        return
    layer_id = st.radio("地图图层", ids, horizontal=True, label_visibility="collapsed",
                        format_func=lambda x: names.get(x, x), key="map-sc-" + cid + "-" + loc_id)
    st.markdown('<div class="sf-map">' + map_svg(e, loc_id, layer_id) + '</div>', unsafe_allow_html=True)
    known = len(set(e.map_data().get("discovered") or []))
    total = len({n.get("id") for layer in layers for n in (layer.get("nodes") or [])})
    st.markdown('<div class="sf-mapnote">已点亮 ' + str(known) + ' / ' + str(total) +
                ' 个节点 · 只有走过或打听过的地方才会亮起</div>', unsafe_allow_html=True)
    others = [l for l in _known_locations(e, loc_id) if l["id"] != loc_id]
    if others:
        with st.expander("出发 / TRAVEL · 已点亮 " + str(len(others)) + " 处", expanded=False):
            cols = st.columns(2)
            for i, loc in enumerate(others):
                with cols[i % 2]:
                    if st.button("→ " + str(loc["name"]), key="mg-" + cid + "-" + str(loc["id"]),
                                 use_container_width=True):
                        SS["_travel_to"] = str(loc["name"])
                        st.rerun()


def _scene_fallback_options(e: wc.WorldEngine, loc_id: str, limit: int = 5) -> list[str]:
    """离线/模型失败时的 5 个行动选项；任何一步失败都不能让选项整组消失。"""
    out: list[str] = []

    def add(q: str) -> None:
        q = str(q or "").strip()
        if q and q not in out:
            out.append(q)

    try:
        for q in quick_actions(str((e.meta or {}).get("id") or ""), loc_id, e=e):
            add(q)
    except Exception:  # noqa: BLE001
        pass
    try:
        names = [n.get("name") for n in e.npcs() if n.get("name")]
    except Exception:  # noqa: BLE001
        names = []
    if names:
        add("问" + str(names[0]) + "，刚才的话是什么意思")
        add("检查一下自己身上的物品")
    try:
        known = _known_locations(e, loc_id)
    except Exception:  # noqa: BLE001
        known = []
    for loc in known:
        if str(loc.get("id")) != str(loc_id):
            add("前往" + str(loc.get("name") or ""))
    for q in ("先看四周，再决定碰什么", "回想一下最近的线索", "原地等一会儿，听听动静",
              "找个安全的地方整理思绪", "检查一下自己身上的物品"):
        add(q)
    return out[:limit]


def _scene_ai_options(e: wc.WorldEngine, conn, loc_id: str, script_id: str, limit: int = 5) -> list[str]:
    """有 API Key 时：让模型按当前剧情生成 5 个下一步行动选项。"""
    if conn is None:
        return []
    try:
        msgs = [m for m in e.messages() if (m.get("loc") or loc_id) == loc_id]
        lines = []
        for m in msgs[-10:]:
            r = m.get("role")
            c = str(m.get("content") or "").strip().replace("\n", " ")
            if r == "user":
                lines.append("玩家：" + c)
            elif r == "dice" and isinstance(m.get("check"), dict):
                ch = m["check"]
                lines.append("检定：" + str(ch.get("label")) + " " + str(ch.get("total")) + "/" +
                             str(ch.get("dc")) + ("成功" if ch.get("ok") else "失败"))
            elif r == "dm":
                lines.append("旁白：" + c)
            elif r == "system":
                lines.append("系统：" + c)
        w = e.meta
        loc = next((x for x in e.locations() if x["id"] == loc_id), {})
        script = next((x for x in e.scripts() if x.get("id") == script_id), None)
        ctx = ("世界书：" + str(w.get("name") or "") + "\n地点：" + str(loc.get("name") or "") +
               " — " + str(loc.get("desc") or ""))
        if script:
            ctx += "\n剧本：" + str(script.get("title") or "")
        ctx += "\n\n最近场景：\n" + "\n".join(lines[-8:])
        reply = conn.chat([
            {"role": "system", "content": "你是跑团 DM 的选项助手。你只输出 5 行下一步行动选项，"
             "不要编号、不要解释、不要多余文字。每条 8–22 个汉字，从不同角度出发（观察、询问、调查、"
             "移动、交涉、冒险等），必须紧扣当前场景与刚发生的事，不引入未出现的设定。"},
            {"role": "user", "content": ctx + "\n\n请给出 5 个玩家此刻可以采取的具体行动选项，每行一条。"},
        ], temperature=0.9, max_tokens=220)
        out: list[str] = []
        for line in str(reply or "").splitlines():
            s = re.sub(r"^\s*(?:[-*•·]+|\d+[.、)．]|[一二三四五][、.])\s*", "", line).strip()
            s = s.strip("\"'“”‘’「」").strip()
            s = re.sub(r"\s+", " ", s)
            if not s or len(s) < 2:
                continue
            if len(s) > 28:
                s = s[:28]
            if s not in out:
                out.append(s)
        for q in _scene_fallback_options(e, loc_id, limit=limit):
            if len(out) >= limit:
                break
            if q not in out:
                out.append(q)
        return out[:limit]
    except Exception:  # noqa: BLE001 - 选项是增值，不因模型失败影响行动
        return _scene_fallback_options(e, loc_id, limit=limit)


def _dice_roll_html(view: dict) -> str:
    mode = str(view.get("mode") or "idle")
    check = view.get("check") if isinstance(view.get("check"), dict) else None
    target = None
    label = "等待检定"
    formula = "输入行动；有检定时会在这里掷骰。"
    outcome = ""
    note = ""
    if mode == "check" and check:
        target = int(check.get("roll") or 1)
        rolls = check.get("rolls") or [target]
        extra = ""
        if len(rolls) > 1:
            extra = "（" + "/".join(str(x) for x in rolls) + " " + (
                "取高" if check.get("mode") == "advantage" else "取低") + "）"
        label = str(check.get("label") or "检定")
        formula = ("d20 " + str(target) + extra + " + " + str(check.get("mod")) + " = " +
                   str(check.get("total")) + " · 难度 " + str(check.get("dc")))
        outcome = "成功" if check.get("ok") else "失败"
        note = str(view.get("text") or "")
    elif mode == "manual":
        target = int(view.get("value") or 1)
        label = "命运骰"
        formula = "d20 " + str(target) + " · 仅作趣味，不改变属性与判定"
        note = "你想掷就掷——它不记账，也不改命。"
    elif mode == "idle":
        note = str(view.get("note") or "")
    ok_cls = ""
    if mode == "check" and check:
        ok_cls = " ok" if check.get("ok") else " bad"
    num_txt = str(target) if target is not None else "—"
    spin = " spin" if target is not None else ""
    note_html = '<div class="dw-note">' + esc(note[:70]) + '</div>' if note else ""
    html = (
        '<!doctype html><html><head><meta charset="utf-8"><style>'
        '@font-face{font-family:"Noto Serif SC";src:url("/app/static/world/fonts/noto-serif-sc-400.woff2") format("woff2");font-weight:400;font-display:swap}'
        '@font-face{font-family:"Noto Serif SC";src:url("/app/static/world/fonts/noto-serif-sc-600.woff2") format("woff2");font-weight:600;font-display:swap}'
        'html,body{margin:0;padding:0;background:transparent;color:#211A12;font-family:"Noto Serif SC",Georgia,serif;}'
        '.dw{display:flex;align-items:center;gap:12px;padding:2px 2px 0;min-height:104px;box-sizing:border-box}'
        '.die{flex:0 0 82px;width:82px;height:82px;border-radius:50%;position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;'
        'border:2px solid #7A2F1F;color:#7A2F1F;background:radial-gradient(circle at 35% 28%,#FBF4E4,#EFE2C8);'
        'box-shadow:inset 0 0 0 5px #F4EDDC,inset 0 0 0 6px rgba(122,47,31,.45),0 2px 0 rgba(60,44,25,.18);}'
        '.die .num{font-family:Georgia,"Times New Roman",serif;font-size:34px;line-height:1;font-weight:700;letter-spacing:.02em}'
        '.die .cap{font-size:7px;letter-spacing:.3em;margin-top:1px;color:#8B6A3F}'
        '.die.ok{border-color:#3E6B4F;color:#3E6B4F;box-shadow:inset 0 0 0 5px #F4EDDC,inset 0 0 0 6px rgba(62,107,79,.45),0 2px 0 rgba(60,44,25,.18)}'
        '.die.bad{border-color:#7A2F1F;color:#7A2F1F}'
        '.die.spin{animation:nv-roll .95s cubic-bezier(.2,.75,.25,1)}'
        '@keyframes nv-roll{0%{transform:rotate(-220deg) scale(.72);opacity:.25}55%{transform:rotate(28deg) scale(1.08);opacity:1}100%{transform:rotate(0) scale(1)}}'
        '.dw-meta{flex:1;min-width:0}'
        '.dw-lab{font-size:10px;letter-spacing:.22em;color:#8B6A3F;font-family:Georgia,serif;text-transform:uppercase}'
        '.dw-res{font-size:15px;font-weight:600;margin:2px 0 2px;color:#211A12;line-height:1.3}'
        '.dw-res .ok{color:#3E6B4F}.dw-res .bad{color:#9A4A37}'
        '.dw-form{font-size:11px;color:#5B4A36;line-height:1.45}'
        '.dw-note{font-size:10px;color:#8B775D;margin-top:2px;line-height:1.4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'
        '</style></head><body>'
        '<div class="dw"><div class="die' + ok_cls + spin + '" id="die"><span class="num" id="num">' + num_txt +
        '</span><span class="cap">D20</span></div>'
        '<div class="dw-meta"><div class="dw-lab">DICE / 投骰</div>'
        '<div class="dw-res">' + esc(label) + ((' · <span class="' + ('ok' if ok_cls == ' ok' else 'bad') + '">' + outcome + '</span>') if outcome else '') + '</div>'
        '<div class="dw-form">' + esc(formula) + '</div>' + note_html + '</div></div>'
        '<script>(function(){var target=' + ('null' if target is None else str(target)) + ';'
        'var el=document.getElementById("num");if(target===null||!el){return;}var n=0;'
        'var timer=setInterval(function(){n++;if(n>=11){clearInterval(timer);el.textContent=String(target);return;}'
        'el.textContent=String(1+Math.floor(Math.random()*20));},70);})();</script>'
        '</body></html>'
    )
    return html


def _scene_take_turn(e: wc.WorldEngine, cid: str, loc_id: str, text: str, conn, script_id: str) -> dict:
    """执行一次行动，并刷新投骰展示与（有 Key 时）5 个 AI 选项。"""
    text = text.strip()
    with st.spinner("正在落笔……"):
        res = e.turn(text, loc_id, connector=conn, module_id=script_id)
    cv.update_after_turn(cid, res)
    SS.engines["conv-" + cid] = e
    new_loc = str(res.get("loc_id") or loc_id)
    seq = int(SS.get("_roll_seq") or 0) + 1
    SS["_roll_seq"] = seq
    chk = res.get("check")
    if chk:
        SS["_roll_view"] = {"mode": "check", "check": chk, "seq": seq, "text": text}
    elif res.get("travel"):
        trv = res.get("travel") or {}
        note = ("抵达：" + str(trv.get("dest_name") or "")) if trv.get("arrived") else (
            "行进中：" + str(trv.get("dest_name") or "") + "（" + str(trv.get("progress")) + "/" +
            str(trv.get("total")) + "）")
        SS["_roll_view"] = {"mode": "idle", "seq": seq, "note": note}
    else:
        SS["_roll_view"] = {"mode": "idle", "seq": seq, "note": "这一回合没有触发检定。"}
    opts: list[str] = []
    if conn is not None:
        with st.spinner("正在推演下一步……"):
            opts = _scene_ai_options(e, conn, new_loc, script_id)
    SS["_scene_opts"] = {"key": _opts_key(cid, new_loc, e.world.tick), "items": opts}
    return res


def _scene_roll_panel(e: wc.WorldEngine, options: list[str], cid: str, loc_id: str, conn, script_id: str) -> None:
    view = SS.get("_roll_view")
    if not isinstance(view, dict):
        latest = None
        for m in e.messages():
            if m.get("role") == "dice" and isinstance(m.get("check"), dict) and (m.get("loc") or loc_id) == loc_id:
                latest = m.get("check")
        if latest:
            view = {"mode": "check", "check": latest, "seq": 1, "text": ""}
        else:
            view = {"mode": "idle", "seq": 0, "note": ""}
        SS["_roll_view"] = view
    components.html(_dice_roll_html(view), height=112, scrolling=False)
    if st.button("投一次 d20 · 命运骰（不计入判定）", key="roll-manual-" + cid, use_container_width=True):
        seq = int(SS.get("_roll_seq") or 0) + 1
        SS["_roll_seq"] = seq
        SS["_roll_view"] = {"mode": "manual", "value": random.randint(1, 20), "seq": seq}
        st.rerun()
    st.markdown('<div class="sf-head" style="margin-top:6px"><span class="kicker">CHOICES / 行动选项</span>'
                '<span class="sf-sub">每轮 5 个</span></div>', unsafe_allow_html=True)
    if conn is None:
        st.markdown('<div class="sf-empty">填入 API Key 后，每轮结束会由模型按剧情给出 5 个行动选项；'
                    '现在可以直接在左侧输入行动。</div>', unsafe_allow_html=True)
        return
    if options:
        for i, opt in enumerate(options[:5]):
            if st.button(opt, key="opt-" + cid + "-" + str(e.world.tick) + "-" + str(i),
                         use_container_width=True):
                _scene_take_turn(e, cid, loc_id, opt, conn, script_id)
                st.rerun()
    else:
        st.markdown('<div class="sf-empty">还没有推演出下一步；直接输入行动即可。</div>', unsafe_allow_html=True)


def page_scene() -> None:
    cid = str(SS.get("c") or "")
    record = cv.load_conversation(cid) if cid else None
    if record is None:
        section("SCENE / 对话场景")
        st.markdown('<div class="emptybig"><div class="kicker">NO ACTIVE DIALOGUE</div>'
                    '<h2>还没有正在进行的对话。</h2>'
                    '<p class="lead">一场对话把主世界书、DLC 世界书、剧本、出场人物与叙述视角绑在一起，'
                    '并拥有自己的事件、记忆与地图解锁。先去对话页选一场，或新建一场。</p></div>',
                    unsafe_allow_html=True)
        if st.button("去对话页 →", key="scene-no-conv", type="primary", use_container_width=True):
            go("dialogue")
        return
    e = conv_engine(cid)
    w = e.meta
    wid = str(record.get("main_world") or "")
    SS.w = wid
    valid = [x["id"] for x in e.locations()]
    loc_id = str(record.get("loc_id") or "")
    if loc_id not in valid:
        loc_id = valid[0] if valid else "start"
        record["loc_id"] = loc_id
        cv.touch(cid, loc_id=loc_id)
    SS.l = loc_id
    script_id = str(record.get("script_id") or "")
    SS.module = script_id
    p = profile()
    sheet = e.sheet()
    back("回到对话列表", "dialogue", w=wid)
    sig = "|".join([cid, loc_id, script_id, str(p.get("character", "")),
                    ",".join(sorted(pl["id"] for pl in e.plugins() if pl["enabled"])),
                    ",".join(e.party_ids())])
    pending = e.review_entry(loc_id, script_id, p)
    has_warn = any(i.get("level") == "warn" for i in pending)
    if has_warn and SS.get("review_ack") != sig:
        SS.review_ack = sig
        review_dialog(pending)
    conn = _connector()
    online = conn is not None
    scene_banner(wid, loc_id, e=e, record=record)

    # 从地图面板点了目的地：立刻出发展开一次旅行回合
    travel_to = str(SS.pop("_travel_to", "") or "")
    if travel_to:
        res = _scene_take_turn(e, cid, loc_id, "前往" + travel_to, conn, script_id)
        SS._flash = ("已抵达「" + travel_to + "」。" if (res.get("travel") or {}).get("arrived")
                     else "正在前往「" + travel_to + "」。")
        st.rerun()

    # 有 Key 时：每轮结束给出 5 个 AI 行动选项（按 cid/地点/回合缓存）
    opts: list[str] = []
    if conn is not None:
        okey = _opts_key(cid, loc_id, e.world.tick)
        cache = SS.get("_scene_opts")
        if not isinstance(cache, dict) or cache.get("key") != okey:
            with st.spinner("正在推演下一步选项……"):
                items = _scene_ai_options(e, conn, loc_id, script_id)
            SS["_scene_opts"] = {"key": okey, "items": items}
            cache = SS["_scene_opts"]
        opts = list(cache.get("items") or [])

    _pv = next((x["name"] for x in wc.POVS if x["id"] == wc.pov_of(w)), "跑团视角")
    _pl = len(e.players())
    _chip = ('<span class="modechip on">在线 · 模型叙事</span>' if online else
             '<span class="modechip">离线 · 本地规则</span>')

    # 四栏书页：左列 角色状态/队伍 + 时间/日志；中列 对话框 + 输入栏；
    # 右列 地图 + 选项/投骰区。横线对齐由 CSS 控制。
    with st.container(key="sc-deck"):
        cols = st.columns([1.02, 2.72, 1.12], gap="small")
        with cols[0]:
            with st.container(key="sc-left"):
                with st.container(key="sc-status"):
                    _scene_status_box(e, p, sheet, w, loc_id)
                with st.container(key="sc-log"):
                    _scene_log_panel(e, p, loc_id)
        with cols[1]:
            with st.container(key="sc-mid"):
                with st.container(key="sc-dialog"):
                    hc = st.columns([1.4, 0.55, 0.55, 0.55, 2.0], gap="small")
                    with hc[0]:
                        st.markdown('<div class="kicker sf-dlg-title">DIALOGUE / 对话框</div>',
                                    unsafe_allow_html=True)
                    with hc[1]:
                        with st.popover("记忆", use_container_width=True):
                            _scene_memory_panel(e, w, loc_id)
                    with hc[2]:
                        with st.popover("剧本", use_container_width=True):
                            _scene_script_panel(e, w, script_id)
                    with hc[3]:
                        scene_detail_popover(wid, loc_id, e, p, sheet, script_id, cid=cid)
                    with hc[4]:
                        st.markdown('<div class="sf-live">' + _chip + esc(_pv) +
                                    (('　' + esc(e.time_label())) if e.time_label() else '') + '</div>',
                                    unsafe_allow_html=True)
                    with st.container(key="scene-chat"):
                        components.html(chat_html(wid, loc_id, e=e, module_id=script_id),
                                        height=430, scrolling=True)
                with st.container(key="sc-input"):
                    with st.form("act-" + cid, clear_on_submit=True):
                        c1, c2 = st.columns([5.2, 1.0])
                        with c1:
                            typed = st.text_input("行动", placeholder="你要做什么？说，或者做。（Enter 提交）",
                                                  label_visibility="collapsed", key="act-text-" + cid)
                        with c2:
                            sent = st.form_submit_button("执行 →", use_container_width=True)
                    if sent and typed.strip():
                        _scene_take_turn(e, cid, loc_id, typed.strip(), conn, script_id)
                        st.rerun()
                    st.markdown('<div class="sf-hint">Enter 提交 · 离线由本地规则掷骰与写旁白；'
                                '在线时把世界书、记忆与最近对话交给模型。</div>', unsafe_allow_html=True)
        with cols[2]:
            with st.container(key="sc-right"):
                with st.container(key="sc-mapbox"):
                    _scene_map_widget(e, loc_id, cid)
                with st.container(key="sc-roll"):
                    _scene_roll_panel(e, opts, cid, loc_id, conn, script_id)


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
# 八、新手教程 / 说明书
# =====================================================================
def _tutorial_fill_example() -> None:
    """把示例世界转成 v2 创作草稿（不直接发布，用户仍可修改）。"""
    SS["_tutorial_wb_seed"] = True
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
    rec = cv.create_conversation(wid, title=(meta.get("name") or "雾港纪事") + " 001")
    SS.w = wid
    SS.l = rec["loc_id"]
    SS.c = rec["id"]
    SS.module = ""
    SS.kind = "worldbook"
    go("scene", c=rec["id"], w=wid, l=rec["loc_id"])


def page_tutorial() -> None:
    total = len(guide.TUTORIAL_STEPS)
    done = sum(1 for i in range(1, total + 1) if SS.get("tut-done-%d" % i))
    st.markdown(
        '<div class="guide-hero"><div class="gt">'
        '<div class="script">First Steps</div>'
        '<div class="kicker">新手教程 · QUICK START</div>'
        '<h1>第一次翻开夜航，<br>从这里开始。</h1>'
        '<p>七步，从空书架走到第一回合。每一步都有一句该做什么、一个可以点的按钮；'
        '做完一步就勾一下，进度会留在这次会话里。也可以先跳到「说明书」查细节。</p>'
        '</div></div>',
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
            action = step.get("action", "none")
            if action == "example":
                if st.button("用示例填进创作页 →", key="tut-example", type="primary"):
                    _tutorial_fill_example()
                    go("create", kind="worldbook")
            elif action == "character":
                if st.button("去做一张角色卡 →", key="tut-character"):
                    go("create", kind="character")
            elif action == "dialogue":
                _mains = [w for w in wc.WORLDS if not w.get("dlc_parent")]
                if _mains:
                    _wcols = st.columns(min(3, len(_mains)))
                    for _j, _w in enumerate(_mains[:3]):
                        with _wcols[_j]:
                            if st.button("开启《" + _w["name"] + "》的对话", key="tut-dialogue-" + _w["id"],
                                         use_container_width=True):
                                go("dialogue", w=_w["id"])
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
def _perm_labels() -> list[tuple[str, str, str]]:
    return list(sm.PERMISSION_LABELS)


def _script_studio(wid: str, w: dict) -> None:
    """在世界书详情右栏保存剧本（挂在当前世界书下，可为主书或 DLC 书）。"""
    st.markdown('<div class="kicker">NEW SCRIPT / 写一个剧本</div>', unsafe_allow_html=True)
    st.caption("剧本必须挂在一本世界书下。它只写三幕、钩子、报酬与权限，不重写世界观。")
    with st.form("script-form-" + wid, clear_on_submit=True):
        title = st.text_input("剧本名", max_chars=40, placeholder="例如：雾港的第七盏灯", key="scf-title-" + wid)
        pitch = st.text_area("一句话梗概", height=70, placeholder="谁要什么，谁挡路，代价是什么。", key="scf-pitch-" + wid)
        scenes = st.text_area("三幕（每行一幕：地点|发生什么）", height=90,
                              placeholder="旧码头|先过守夜人这一关\n灯塔|灯油只剩最后一夜\n雾里|有人先开了枪",
                              key="scf-scenes-" + wid)
        hooks = st.text_area("钩子（每行一条）", height=70, key="scf-hooks-" + wid,
                             placeholder="守夜人请你查一桩不该发生的失踪")
        c1, c2, c3 = st.columns(3)
        with c1:
            level = st.text_input("等级", value="1–3 级", max_chars=12, key="scf-level-" + wid)
        with c2:
            players = st.text_input("人数", value="1–4 人", max_chars=12, key="scf-players-" + wid)
        with c3:
            length = st.text_input("时长", value="2 次聚会", max_chars=12, key="scf-length-" + wid)
        reward = st.text_input("报酬", max_chars=80, placeholder="一盏不灭的灯，以及一个名字。", key="scf-reward-" + wid)
        st.markdown('<div class="kicker" style="margin-top:6px">PERMISSIONS / 剧本权限</div>', unsafe_allow_html=True)
        perms: dict[str, bool] = {}
        pcols = st.columns(2)
        for i, (key, label, desc) in enumerate(_perm_labels()):
            with pcols[i % 2]:
                perms[key] = st.checkbox(label, value=True, help=desc, key="scf-perm-" + key + "-" + wid)
        dlc_opts = [str(x.get("id")) for x in cv.dlc_worlds_for(wid)]
        compat: list[str] = []
        if dlc_opts:
            compat = st.multiselect("兼容哪些 DLC 世界书（可选）", dlc_opts,
                                    format_func=lambda x: str((wc.WORLD_INDEX.get(x) or {}).get("name") or x),
                                    key="scf-dlc-" + wid)
        submitted = st.form_submit_button("保存剧本", use_container_width=True)
    if submitted:
        if not title.strip():
            st.warning("先给剧本一个名字。")
            return
        try:
            row = sm.add_script(wid, {
                "title": title.strip(), "pitch": pitch.strip(),
                "scenes": [x for x in scenes.splitlines() if x.strip()],
                "hooks": [x for x in hooks.splitlines() if x.strip()],
                "reward": reward.strip(), "level": level.strip(), "players": players.strip(),
                "length": length.strip(), "permissions": perms, "dlc_worlds": compat,
            }, author=profile()["name"])
            SS._flash = "已把剧本《" + str(row["title"]) + "》挂到《" + str(w.get("name") or "") + "》下。"
            st.rerun()
        except Exception as exc:  # noqa: BLE001 - 保存失败给出可读原因
            st.warning("保存失败：" + str(exc))


def _conv_turn_count(rec: dict) -> int:
    return int(rec.get("turns") or 0)


def page_dialogue() -> None:
    section("DIALOGUES / 对话")
    st.markdown('<div class="sub" style="color:var(--muted);font-size:.86rem;margin-bottom:10px">'
                '一场对话 = 主世界书 + 可选 DLC 世界书 + 可选剧本 / DLC 剧本 + 出场人物 + 叙述视角。'
                '每场对话自动存档（如「雾港纪事 001」），同一本世界书可以开任意多场互不干扰的对话。</div>',
                unsafe_allow_html=True)
    convs = _all_conversations()
    if convs:
        st.markdown('<div class="kicker" style="margin:4px 0 8px">SAVED DIALOGUES / 继续一场对话</div>',
                    unsafe_allow_html=True)
        for rec in convs:
            cid = str(rec.get("id"))
            main = str(rec.get("main_world") or "")
            extras = []
            if rec.get("dlc_names"):
                extras.append("DLC：" + "、".join(str(x) for x in rec["dlc_names"]))
            if rec.get("script_title"):
                extras.append("剧本：" + str(rec["script_title"]))
            if rec.get("dlc_script_titles"):
                extras.append("DLC 剧本：" + "、".join(str(x) for x in rec["dlc_script_titles"]))
            if rec.get("character_name"):
                extras.append("人物：" + str(rec["character_name"]))
            if rec.get("pov"):
                extras.append("视角：" + next((x["name"] for x in wc.POVS if x["id"] == rec["pov"]), str(rec["pov"])))
            st.markdown('<div class="dlg-card"><div class="dlg-head"><div><div class="kicker">DIALOGUE / ' +
                        esc(str(rec.get("updated_at") or "")) + '</div><h3>' + esc(str(rec.get("title") or "未命名对话")) +
                        '</h3><div class="sub">《' + esc(str(rec.get("main_name") or main)) + '》 · 第 ' +
                        str(_conv_turn_count(rec) + 1) + ' 回合待续</div></div>'
                        '<div class="dlg-tags">' + "".join('<span class="chip">' + esc(x) + '</span>' for x in extras) +
                        '</div></div></div>', unsafe_allow_html=True)
            bcols = st.columns([1.2, 0.8, 3.0])
            with bcols[0]:
                if st.button("继续这场对话 →", key="dlg-go-" + cid, type="primary", use_container_width=True):
                    e = cv.engine_for(cid)
                    rec2 = cv.load_conversation(cid) or rec
                    go("scene", c=cid, w=str(rec2.get("main_world") or ""),
                       l=str(rec2.get("loc_id") or (e.locations()[0]["id"] if e.locations() else "start")))
            with bcols[1]:
                if st.button("删除", key="dlg-del-" + cid, use_container_width=True):
                    SS["dlg_del_arm"] = cid
                    st.rerun()
            with bcols[2]:
                if SS.get("dlg_del_arm") == cid:
                    st.warning("删除后这场对话的事件、记忆与存档都会消失，世界书本身不受影响。")
                    if st.button("确认删除这场对话", key="dlg-del-yes-" + cid, use_container_width=True):
                        cv.delete_conversation(cid)
                        _forget_conversation(cid)
                        SS["dlg_del_arm"] = ""
                        SS._flash = "已删除对话「" + str(rec.get("title") or "") + "」。"
                        st.rerun()
    else:
        st.markdown('<div class="emptybig"><div class="kicker">DIALOGUE / 还没有对话</div>'
                    '<h2>先开一场对话。</h2>'
                    '<p class="lead">挑一本主世界书，可以再夹 DLC 世界书、剧本、DLC 剧本与出场人物；'
                    '选好叙述视角，夜航就替你建一场有独立存档的对话。没有剧本也能直接开。</p></div>',
                    unsafe_allow_html=True)

    st.markdown('<div class="kicker" style="margin:16px 0 8px">NEW DIALOGUE / 开一场新对话</div>',
                unsafe_allow_html=True)
    if not wc.WORLDS:
        st.markdown('<div class="empty">书架还是空的。先写一本世界书，才能开对话。</div>', unsafe_allow_html=True)
        if st.button("去写世界书 →", key="dlg-no-world", type="primary"):
            go("create")
        return
    opens = [str(x.get("id")) for x in wc.WORLDS if not x.get("dlc_parent")] or [str(x.get("id")) for x in wc.WORLDS]
    if SS.get("dlg-main") not in opens:
        SS["dlg-main"] = SS.get("w") if SS.get("w") in opens else opens[0]

    def _dlg_reset() -> None:
        # 主世界书变了，DLC / 剧本等依赖项自动重选
        for key in list(SS.keys()):
            if key.startswith(("dlg-dlc-", "dlg-script-", "dlg-dsc-")):
                SS.pop(key, None)

    st.markdown('<div class="kicker">01 · 主世界书</div>', unsafe_allow_html=True)
    main = st.selectbox("主世界书", opens, key="dlg-main",
                        format_func=lambda x: str((wc.WORLD_INDEX.get(x) or {}).get("name") or x),
                        on_change=_dlg_reset, label_visibility="collapsed")
    main_meta = wc.WORLD_INDEX.get(main) or {}
    main_name = str(main_meta.get("name") or "未命名世界")

    st.markdown('<div class="kicker">02 · DLC 世界书（可选）</div>', unsafe_allow_html=True)
    dlc_opts = [str(x.get("id")) for x in cv.dlc_worlds_for(main)]
    if dlc_opts:
        dlc_ids = st.multiselect("DLC 世界书", dlc_opts, key="dlg-dlc-" + main,
                                 format_func=lambda x: str((wc.WORLD_INDEX.get(x) or {}).get("name") or x),
                                 label_visibility="collapsed")
    else:
        dlc_ids = []
        st.caption("这本世界书还没有 DLC。可以在世界书详情右栏「写 DLC 世界书」新增一份增量补丁。")

    scripts = sm.scripts_for(main)
    by_id = {str(x.get("id")): x for x in scripts}
    st.markdown('<div class="kicker">03 · 剧本（可选）</div>', unsafe_allow_html=True)
    if scripts:
        script_opts = [""] + list(by_id)
        script_id = st.selectbox("剧本", script_opts, key="dlg-script-" + main,
                                 format_func=lambda x: "不使用剧本，自由开局" if not x else
                                 str(by_id.get(x, {}).get("title") or x),
                                 label_visibility="collapsed")
    else:
        script_id = ""
        st.caption("这本世界书下还没有剧本。可以自由开局，或去世界书详情右栏写一个。")
    script = by_id.get(script_id) or {}
    perms = sm.normalize_permissions(script.get("permissions"))

    st.markdown('<div class="kicker">04 · DLC 剧本（可选，进对话）</div>', unsafe_allow_html=True)
    dsc_opts = [str(x.get("id")) for x in cv.dlc_script_candidates(main, dlc_ids)
                if str(x.get("id")) != script_id]
    dsc_ids: list[str] = []
    if dsc_opts:
        if perms.get("dlc_scripts", True):
            key = "dlg-dsc-" + main + "-" + str(abs(hash((tuple(dlc_ids), script_id))))
            dsc_ids = st.multiselect("DLC 剧本", dsc_opts, key=key, label_visibility="collapsed",
                                     format_func=lambda x: str((sm.get_script(x) or {}).get("title") or x))
        else:
            st.caption("当前剧本不允许额外插入 DLC 剧本。")
    else:
        st.caption("没有可插入的 DLC 剧本；或先在 DLC 世界书下写一个。")

    st.markdown('<div class="kicker">05 · 出场人物</div>', unsafe_allow_html=True)
    if perms.get("custom_characters", True):
        char_opts = [""] + [str(x.get("id")) for x in wc.CHARACTERS]
        char_id = st.selectbox("出场人物", char_opts, key="dlg-char", label_visibility="collapsed",
                               format_func=lambda x: "默认旅人（8 / 8 / 2）" if not x else
                               str((next((c for c in wc.CHARACTERS if str(c.get("id")) == x), {}) or {}).get("name") or x))
        st.caption("也可以先在「角色」页做一张新卡，再回来选。")
    else:
        char_id = ""
        st.caption("当前剧本不允许自建人物，将以默认「旅人」出场。")

    st.markdown('<div class="kicker">06 · 叙述视角</div>', unsafe_allow_html=True)
    script_pov = str(script.get("pov") or "")
    if perms.get("pov_switch", True):
        pov_ids = [str(x.get("id")) for x in wc.POVS]
        default_pov = script_pov if script_pov in pov_ids else wc.pov_of(main_meta)
        pov = st.radio("叙述视角", pov_ids, index=pov_ids.index(default_pov) if default_pov in pov_ids else 0,
                       horizontal=True, key="dlg-pov-" + main, label_visibility="collapsed",
                       format_func=lambda x: next((y["name"] for y in wc.POVS if y["id"] == x), x))
    else:
        pov = script_pov if script_pov in {str(x.get("id")) for x in wc.POVS} else wc.pov_of(main_meta)
        st.caption("当前剧本锁定视角：" + next((y["name"] for y in wc.POVS if y["id"] == pov), pov))

    st.markdown('<div class="kicker">07 · 对话存档名</div>', unsafe_allow_html=True)
    title = st.text_input("对话存档名", max_chars=80, key="dlg-title-" + main, label_visibility="collapsed",
                          placeholder=main_name + " 001（留空自动编号）")
    chosen_titles = [str((by_id.get(script_id) or {}).get("title") or "")] if script_id else []
    chosen_titles += [str((sm.get_script(x) or {}).get("title") or x) for x in dsc_ids]
    summary = "主书《" + main_name + "》"
    if dlc_ids:
        summary += " · DLC " + "、".join(str((wc.WORLD_INDEX.get(x) or {}).get("name") or x) for x in dlc_ids)
    summary += " · 剧本 " + ("、".join(chosen_titles) if chosen_titles else "自由开局")
    summary += " · " + (next((c["name"] for c in wc.CHARACTERS if str(c.get("id")) == char_id), "默认旅人") if char_id else "默认旅人")
    summary += " · " + next((y["name"] for y in wc.POVS if y["id"] == pov), pov)
    st.markdown('<div class="card" style="padding:10px 14px"><div class="sub" style="font-size:.82rem">' +
                esc(summary) + '</div></div>', unsafe_allow_html=True)
    if st.button("开始这场对话 →", key="dlg-create", type="primary", use_container_width=True):
        try:
            rec = cv.create_conversation(main, dlc_ids=dlc_ids, script_id=script_id,
                                         dlc_script_ids=dsc_ids, character_id=char_id, pov=pov,
                                         title=title.strip())
        except Exception as exc:  # noqa: BLE001 - 创建失败给出可读原因
            st.error("开不了这场对话：" + str(exc))
        else:
            SS.c = rec["id"]
            SS.w = main
            SS.l = rec["loc_id"]
            SS.engines.pop("conv-" + rec["id"], None)
            SS._flash = "已开启《" + str(rec["title"]) + "》。"
            go("scene", c=rec["id"], w=main, l=rec["loc_id"])


PAGES = {
    "hall": page_hall,
    "worlds": page_worlds,
    "world": page_world,
    "chars": page_chars,
    "dialogue": page_dialogue,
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
    if _qp.get("c"):
        SS.c = _qp.get("c")
    if _qp.get("page") in PAGES:
        SS.page = _qp.get("page")
    SS._booted = True

sidebar_nav()
topbar()
_book_motion()

if SS.page == "world" and SS.get("w") not in wc.WORLD_INDEX:
    SS.page = "hall"
if SS.page == "scene" and not (SS.get("c") or SS.get("w") in wc.WORLD_INDEX):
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
