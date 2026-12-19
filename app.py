"""AI 跑团记忆引擎 · Web 版（Streamlit 单文件前端）。

启动：streamlit run app.py
左侧：战役存档 / API Key / 角色面板 / 记忆树；右侧：ChatGPT 式对话（流式打字机）。
所有引擎与大模型调用都包在 try/except 里——单个回合出错只提示，不白屏。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import streamlit as st  # noqa: E402

import game_loop as gl  # noqa: E402
import local_settings as ls  # noqa: E402
from llm_connector import DEFAULT_BASE_URL, DEFAULT_MODEL, make_connector  # noqa: E402

st.set_page_config(page_title="AI 跑团记忆引擎", page_icon="🎲", layout="wide")

WELCOME = (
    "**酒馆的门在你身后合上。** 炉火噼啪作响，老板正擦着杯子，角落里有个醉汉嘟囔着什么。\n\n"
    "你可以说：我推开门，走向吧台。"
)


WIZARD_ITEMS = (
    "左侧「API Key」显示 sk- 开头（不填也能玩，走离线规则叙事）",
    "发一句话后，首字在 3 秒内出现",
    "回复是逐字蹦出来的（流式打字机）",
    "回复下方「本回合引擎记录了什么」里，新事件不是「无」",
    "左侧记忆树多出一条带权重标注的节点",
)


def _wizard_finished() -> bool:
    return bool(st.session_state.get("wizard_done"))


@st.dialog("开始之前：30 秒自检")
def _first_run_wizard() -> None:
    """首次进入（本地还没有任何战役存档）时弹一次，勾完就永不打扰。"""
    st.markdown(
        "这是你的第一个战役。**不填 Key 也能玩**——叙事走本地规则，事件与记忆照样真实落库；"
        "填了 Key 才是完全体（逐字流式、自由叙事）。"
    )
    st.markdown("**五项自检**（照着做一遍就知道链路通不通）：")
    checked = []
    for idx, item in enumerate(WIZARD_ITEMS):
        checked.append(st.checkbox(item, key="wizard_item_%d" % idx))
    st.caption("任何一项不过，先看 docs/API-KEY-CHECKLIST.md（侧栏与 README 都有入口）。")
    col_a, col_b = st.columns(2)
    if col_a.button("进入酒馆", type="primary", use_container_width=True):
        st.session_state.wizard_done = True
        st.rerun()
    if col_b.button("我去填 Key", use_container_width=True):
        st.session_state.wizard_done = True
        st.session_state.wizard_hint = "在左侧「② 大模型」里填 Key，然后把第一句话发出去。"
        st.rerun()
    if all(checked):
        st.success("五项全过 = 在线链路完全打通。放心开团吧。")


def _open_save(save_name: str, force_new: bool = False) -> None:
    """切换/新建战役。任何异常都降级为空场景，绝不让页面崩。"""
    try:
        if force_new and save_name not in gl.list_saves():
            gl.create_save(save_name=save_name)
        world, loaded = gl.load_or_new(save_name=save_name)
        st.session_state.world = world
        st.session_state.loaded = loaded
        st.session_state.save_name = save_name
        st.session_state.messages = [{"role": "assistant", "content": WELCOME}]
        st.session_state.rows = gl.retrieve_context(world)
        st.session_state.last = {}
        st.session_state.boot_error = ""
        st.session_state.pop("rebuild_msg", None)
    except Exception as exc:  # noqa: BLE001
        st.session_state.world = None
        st.session_state.save_name = save_name
        st.session_state.rows = []
        st.session_state.last = {}
        st.session_state.messages = [{"role": "assistant", "content": WELCOME}]
        st.session_state.boot_error = str(exc)


if "world" not in st.session_state:
    existing = gl.list_saves()
    _open_save(existing[0] if existing else gl.DEFAULT_SAVE)

world = st.session_state.get("world")
if world is None:
    st.error("世界初始化失败：" + st.session_state.get("boot_error", "未知原因"))
    if st.button("重试一次"):
        _open_save(st.session_state.get("save_name") or gl.DEFAULT_SAVE)
    st.stop()


# --------------------------------------------------------------------------
# 首启向导：只在「本地还没有任何战役」且本次会话没勾完时弹一次
# --------------------------------------------------------------------------
if not _wizard_finished() and not gl.list_saves():
    _first_run_wizard()

if st.session_state.get("wizard_hint"):
    st.info(str(st.session_state["wizard_hint"]))

# --------------------------------------------------------------------------
# 侧边栏
# --------------------------------------------------------------------------
with st.sidebar:
    st.title("🎲 记忆引擎")
    st.caption("AI 跑团 · 长线记忆不丢失")

    st.subheader("① 战役存档")
    saves = gl.list_saves()
    current = st.session_state.get("save_name") or gl.DEFAULT_SAVE
    options = saves or [current]
    picked = st.selectbox(
        "切换战役", options, index=options.index(current) if current in options else 0
    )
    if picked != current:
        _open_save(picked)
        st.rerun()
    with st.expander("新建战役", expanded=False):
        new_name = st.text_input("战役名", value="", placeholder="例：雾港之夜")
        if st.button("创建并进入") and new_name.strip():
            created = gl.safe_save_name(new_name)
            _open_save(created, force_new=True)
            st.rerun()
    if st.session_state.get("loaded"):
        st.caption("已从存档恢复：" + str(current))
    else:
        st.caption("新开局：" + str(current))

    st.divider()
    st.subheader("② 大模型")
    _saved_key = ls.get_api_key()
    api_key = st.text_input(
        "API Key（留空即离线演示）",
        value=os.environ.get("DEEPSEEK_API_KEY", "") or _saved_key,
        type="password",
        help="DeepSeek 开放平台 sk- 开头的 Key，也可填任意兼容 OpenAI 格式的服务。",
    )
    remember_key = st.checkbox(
        "记住我的 Key（只存本机，不上传）",
        value=bool(_saved_key),
        help="保存在用户目录的 .dnd_memory_engine/settings.json，不进仓库、不外传；共用电脑请勿勾选。",
    )
    if remember_key and api_key and api_key.strip() != _saved_key:
        if ls.set_api_key(api_key):
            st.caption("已记住 Key：" + ls.mask(api_key))
        else:
            st.caption("没能写入本机设置（权限不足？），本次仍可用。")
    elif not remember_key and _saved_key:
        ls.clear_api_key()
        st.caption("已取消记住 Key，本机副本已删除。")
    elif remember_key and _saved_key:
        st.caption("本机已记住 Key：" + ls.mask(_saved_key))
    with st.expander("高级：接口与模型", expanded=False):
        base_url = st.text_input("Base URL", value=ls.get_base_url() or DEFAULT_BASE_URL)
        model = st.text_input("Model", value=ls.get_model() or DEFAULT_MODEL)
        ls.set_base_url(base_url)
        ls.set_model(model)
    if not api_key:
        st.info("离线演示：叙事走本地规则，事件与记忆同样真实落库。")

    st.divider()
    st.subheader("③ 角色面板")
    try:
        view = gl.player_view(world)
        st.markdown("**位置** " + str(view["place"]))
        col_a, col_b = st.columns(2)
        col_a.metric("世界坐标", view["coords"])
        col_b.metric("HP", str(view["hp"]))
        st.markdown("**状态** " + str(view["status"]))
        if view["goal"]:
            st.markdown("**目标** " + str(view["goal"]))
        st.markdown("**背包**")
        if view["backpack"]:
            for item in view["backpack"]:
                st.markdown("- " + str(item))
        else:
            st.caption("（空空如也）")
    except Exception as exc:  # noqa: BLE001
        st.caption("角色面板渲染失败：" + str(exc))

    st.divider()
    st.subheader("④ 记忆树（本回合命中）")
    try:
        for line in gl.memory_lines(st.session_state.get("rows", [])):
            st.markdown(line)
    except Exception as exc:  # noqa: BLE001
        st.caption("记忆渲染失败：" + str(exc))

    stats = st.session_state.get("last", {}).get("stats") or {}
    if stats:
        st.caption(
            "候选 %s → 返回 %s 条；Token %s → %s（精简 %s%%）"
            % (
                stats.get("total_nodes", 0),
                stats.get("returned", 0),
                int(stats.get("candidate_tokens", 0)),
                int(stats.get("returned_tokens", 0)),
                round(100 * stats.get("token_saving_ratio", 0), 1),
            )
        )
    try:
        wv = gl.world_view(world)
        st.caption(
            "空间 %d · 实体 %d · 事件 %d · 记忆 %d · 关系 %d · tick %d"
            % (
                wv["spaces"],
                wv["entities"],
                wv["events"],
                wv["memories"],
                wv["relations"],
                wv["tick"],
            )
        )
    except Exception:  # noqa: BLE001
        pass

    st.divider()
    try:
        st.download_button(
            "导出关系图 DOT",
            data=gl.export_graphviz(world),
            file_name=str(current) + ".dot",
            mime="text/vnd.graphviz",
            use_container_width=True,
        )
    except Exception:  # noqa: BLE001
        pass
    if st.button("重开本战役（清空进度）", use_container_width=True):
        _open_save(current, force_new=True)
        st.rerun()

    with st.expander("高级：恢复 / 重建世界线", expanded=False):
        st.caption(
            "事件流水（events.jsonl）与记忆流水（memories.jsonl）是只追加的真源。"
            "SQLite 索引损坏或被删时，从这里全量重放重建，不需要重开档。"
        )
        rebuild_confirm = st.checkbox(
            "我确认：这会用事件流水覆盖当前 SQLite 状态，操作不可逆",
            key="rebuild_confirm",
        )
        if st.button(
            "从 JSONL 重建本战役", use_container_width=True, disabled=not rebuild_confirm
        ):
            with st.spinner("正在重放事件流水…"):
                report = gl.rebuild_from_jsonl(save_name=current)
            if report.get("ok"):
                st.session_state.rebuild_msg = "重建完成：%s 条事件、%s 条记忆（跳过 %s 条坏记录）" % (
                    report.get("events", 0),
                    report.get("memories", 0),
                    report.get("skipped", 0),
                )
                _open_save(current)
            else:
                st.session_state.rebuild_msg = "重建失败：" + str(report.get("error"))
            st.rerun()
        if st.session_state.get("rebuild_msg"):
            st.success(str(st.session_state["rebuild_msg"]))


# --------------------------------------------------------------------------
# 主聊天区
# --------------------------------------------------------------------------
st.title("🧠 AI 跑团 · 记忆引擎")
st.caption("每句话都会变成可回放的事件；记忆按权重与因果剪枝后才注入上下文。")

for message in st.session_state.get("messages", []):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("你要做什么？（例：我推开门，走向吧台）")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    save_name = st.session_state.get("save_name") or gl.DEFAULT_SAVE
    with st.chat_message("assistant"):
        rows = gl.retrieve_context(world)
        prompt_text = gl.build_prompt(prompt, world, rows)
        context = gl.format_context(rows)
        connector = make_connector(api_key, base_url, model)
        narrative = ""
        error = ""
        try:
            narrative = st.write_stream(connector.stream_narrative(prompt_text, context))
        except Exception as exc:  # noqa: BLE001 - 流式失败退回一次性生成
            error = "流式叙事失败：" + str(exc)
            try:
                narrative = connector.generate_narrative(prompt_text, context)
            except Exception as exc2:  # noqa: BLE001
                narrative = "（DM 这边卡了一下，但这回合仍会被记录。）"
                error += " / " + str(exc2)
            st.markdown(narrative)

        history = "\n".join(
            m["role"] + "：" + m["content"] for m in st.session_state.messages[-8:-1]
        )
        result = gl.finish_turn(
            world,
            connector,
            prompt,
            narrative,
            history_text=history,
            save_name=save_name,
        )
        result["rows"] = rows
        result["stats"] = dict(world.memory.last_stats)
        if error:
            result["error"] = (error + " " + result.get("error", "")).strip()
        if result.get("error"):
            st.warning(str(result["error"])[:500])

        applied = result.get("applied") or {}
        with st.expander("本回合引擎记录了什么", expanded=False):
            st.markdown(
                "- 新事件：%s\n- 新记忆：%s\n- 跳过：%s"
                % (
                    ", ".join(applied.get("events", [])) or "无",
                    ", ".join(applied.get("memories", [])) or "无",
                    ", ".join(applied.get("skipped", [])) or "无",
                )
            )
            saved = result.get("saved") or {}
            if saved:
                st.caption("落库：" + ", ".join("%s=%s" % (k, v) for k, v in saved.items()))

    st.session_state.messages.append({"role": "assistant", "content": narrative})
    st.session_state.rows = gl.retrieve_context(world)
    st.session_state.last = result
    st.rerun()
