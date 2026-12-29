"""夜航 · 世界书 —— 官方插件注册表（单一口径）。

八件官方插件都在这张表里登记一次：`id` 是内部标识，`name` 是中文名，
`cap` 是能力键（引擎按这个键开关行为），`desc` 是界面说明，
`default` 决定新世界是否默认启用（省略 = True）。

想加一件插件，按三步走：
  1. 在这里加一条登记（id 用小写英文，不重复）；
  2. 在 world_core.py 里实现它的行为，并用 self.plugin_on("你的id") 判断开关；
  3. 可选：放一枚图标到 static/world/icons/<id>.svg（或 .png/.webp），
     界面会自动使用；没有图标时显示罗马数字书页框。

注意：这里保留旧字段 `icon`（表情符号）只作兼容，界面已经不再渲染它。
"""
from __future__ import annotations

PLUGINS: list[dict] = [
    {"id": "inventory", "name": "物品栏", "icon": "🎒", "cap": "items", "default": True,
     "desc": "把角色在旅途中捡到的物件、信物、钥匙记在案上，跨地点保留。"},
    {"id": "map", "name": "地图", "icon": "🗺️", "cap": "map", "default": True,
     "desc": "把世界地点画成可读的地图；当前地点高亮，用户世界没配图时按地点自动生成。"},
    {"id": "sheet", "name": "角色面板", "icon": "🛡️", "cap": "stats", "default": True,
     "desc": "体质、理智、声望三条状态，外加身份标签；受伤会真的扣。"},
    {"id": "worldinput", "name": "世界输入", "icon": "📜", "cap": "lore", "default": True,
     "desc": "往世界书里投一条设定或事件，引擎会把它当事实记住，后续叙事会用。"},
    {"id": "timeline", "name": "时线", "icon": "🕯️", "cap": "log", "default": True,
     "desc": "按回合记下这个世界发生过的动作与对话，能回看第几回合、在哪儿。"},
    {"id": "sceneart", "name": "动态视觉", "icon": "🌫️", "cap": "visual", "default": True,
     "desc": "按世界与地点生成一层会呼吸的场景氛围画面，不依赖三方服务，离线也动。"},
    {"id": "voice", "name": "人味语感", "icon": "💬", "cap": "voice", "default": False,
     "desc": "把模型旁白里的翻译腔、套话和总结句压掉；有模型时再审一遍文风，只改说法，不改事实。"},
    {"id": "time", "name": "时间", "icon": "⏳", "cap": "time", "default": True,
     "desc": "让世界有自己的时辰：每回合推进几分钟，场景里显示当前时刻，时间也会写进旁白与记忆。"},
]

PLUGIN_INDEX: dict[str, dict] = {p["id"]: p for p in PLUGINS}


def plugin_ids() -> list[str]:
    """全部已登记插件的 id，按登记顺序。"""
    return [p["id"] for p in PLUGINS]


def default_enabled() -> set[str]:
    """新世界默认启用的插件 id 集合。"""
    return {p["id"] for p in PLUGINS if p.get("default", True)}
