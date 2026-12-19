"""大模型调用封装：前台叙事生成 + 后台事件抽取。

设计要点
--------
1. 只依赖标准库（urllib），不额外引入 SDK；接口兼容 OpenAI Chat Completions，
   DeepSeek 官方地址为 https://api.deepseek.com/v1 ，任何兼容网关亦可。
2. 没有 API Key 时**不报错**，自动降级为 OfflineConnector：用规则生成叙事、
   用关键词抽取事件，保证"点开就能玩"，也方便离线验收。
3. 所有对外方法都不抛裸异常：网络/鉴权/解析问题统一收敛为 LLMError，
   由上层 UI 决定如何提示，绝不让整页崩溃。
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any

DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"


class LLMError(RuntimeError):
    """大模型调用或输出解析失败。"""


# --------------------------------------------------------------------------
# 事件抽取契约（提示词与解析器共用一份，避免两边漂移）
# --------------------------------------------------------------------------
EXTRACTION_SCHEMA = {
    "events": [
        {
            "action_type": "MOVE | ATTACK | TALK | INTERACT",
            "actor_id": "player",
            "target_id": "目标实体 id，无则 null",
            "summary": "一句话概括这个动作",
            "move_to": "仅 MOVE 用，目标空间 id",
            "changes": {"目标实体 id": {"hp": 90, "status": "alive"}},
            "relations": {"familiarity": {"ab": 1, "ba": 0}},
            "payload": {"note": "动作上下文"},
        }
    ],
    "memories": [
        {
            "owner_id": "记忆归属实体 id",
            "subject_id": "记忆对象实体 id",
            "summary": "以 owner 视角的一句话记忆",
            "importance": 0.6,
        }
    ],
}

EXTRACT_HINT = f"""你是跑团记录员。阅读玩家动作与 DM 叙事，抽取结构化增量。
只输出 JSON，不要解释，不要 Markdown 代码块。结构如下：
{json.dumps(EXTRACTION_SCHEMA, ensure_ascii=False, indent=2)}

规则：
- 只记录本回合真实发生的事，不要虚构；
- action_type 只能是 MOVE / ATTACK / TALK / INTERACT 四者之一；
- changes 只写核心状态字段（hp / status / position / alive / attitude）；
- memories 写 1-3 条，owner_id 为"谁记住了这件事"，subject_id 为"关于谁"。
"""

NARRATOR_SYSTEM = """你是一位资深跑团 DM（地下城主）。
风格：第二人称、简短、有画面感，每次 60-160 字，只写玩家能感知到的内容。
必须与给定【记忆上下文】保持一致；上下文没提到的信息不要凭空发明。
不要复述玩家原话，不要输出 JSON，不要解释规则。"""


# --------------------------------------------------------------------------
# 工具函数
# --------------------------------------------------------------------------
def extract_json_block(text: str) -> dict[str, Any]:
    """从可能带 Markdown 围栏或前后废话的输出里挖出第一个 JSON 对象。"""
    if not text or not text.strip():
        raise LLMError("模型返回为空")
    cleaned = text.strip()
    cleaned = re.sub(r"^`{3,}[a-zA-Z]*\s*", "", cleaned)
    cleaned = re.sub(r"`{3,}\s*$", "", cleaned).strip()
    candidates = [cleaned]
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        candidates.append(cleaned[start : end + 1])
    for candidate in candidates:
        try:
            value = json.loads(candidate)
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            continue
    # 最后兜底：逐个右括号收缩
    decoder = json.JSONDecoder()
    for i, ch in enumerate(cleaned):
        if ch != "{":
            continue
        try:
            value, _ = decoder.raw_decode(cleaned[i:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise LLMError(f"无法从模型输出中解析 JSON：{cleaned[:120]}")


def _post_json(url: str, payload: dict[str, Any], api_key: str, timeout: float) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:  # noqa: BLE001 - 读取错误体失败不应覆盖原始错误
            detail = str(exc)
        raise LLMError(f"HTTP {exc.code}：{detail}") from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"网络不可达：{exc.reason}") from exc
    except TimeoutError as exc:
        raise LLMError("请求超时") from exc


def _stream_post(
    url: str, payload: dict[str, Any], api_key: str, timeout: float
):
    """逐块产出 SSE 增量文本（OpenAI 兼容 stream=true）。

    用 urllib 的行迭代读 chunked 响应，不引入 requests/sdk；
    任何网络或结构错误都收敛成 LLMError，由调用方决定是否降级。
    """
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "Accept": "text/event-stream",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            for raw in response:
                line = raw.decode("utf-8", errors="replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                chunk = line[5:].strip()
                if chunk == "[DONE]":
                    break
                try:
                    data = json.loads(chunk)
                except json.JSONDecodeError:
                    continue
                choices = data.get("choices") or []
                if not choices:
                    continue
                piece = (choices[0].get("delta") or {}).get("content")
                if piece:
                    yield piece
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:  # noqa: BLE001
            detail = str(exc)
        raise LLMError(f"HTTP {exc.code}：{detail}") from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"网络不可达：{exc.reason}") from exc
    except TimeoutError as exc:
        raise LLMError("流式请求超时") from exc


# --------------------------------------------------------------------------
# 在线连接器
# --------------------------------------------------------------------------
class LLMConnector:
    """OpenAI 兼容接口的最小封装。"""

    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        model: str = DEFAULT_MODEL,
        timeout: float = 90.0,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
        self.model = (model or DEFAULT_MODEL).strip()
        self.timeout = timeout

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def chat(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.8,
        max_tokens: int = 1200,
    ) -> str:
        if not self.available:
            raise LLMError("未填写 API Key")
        data = _post_json(
            f"{self.base_url}/chat/completions",
            {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": False,
            },
            self.api_key,
            self.timeout,
        )
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"响应结构异常：{str(data)[:200]}") from exc

    def generate_narrative(self, prompt: str, context: str = "") -> str:
        """前台叙事：玩家动作 + 记忆上下文 → DM 回复。"""
        user = f"【记忆上下文】\n{context or '（暂无相关记忆）'}\n\n【玩家动作】\n{prompt}"
        text = self.chat(
            [
                {"role": "system", "content": NARRATOR_SYSTEM},
                {"role": "user", "content": user},
            ]
        )
        return text.strip()

    def stream_narrative(self, prompt: str, context: str = ""):
        """前台叙事的流式版本：逐块产出文本，供 UI 做打字机效果。"""
        if not self.available:
            raise LLMError("未填写 API Key")
        user = f"【记忆上下文】\n{context or '（暂无相关记忆）'}\n\n【玩家动作】\n{prompt}"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": NARRATOR_SYSTEM},
                {"role": "user", "content": user},
            ],
            "temperature": 0.8,
            "max_tokens": 1200,
            "stream": True,
        }
        produced = False
        for piece in _stream_post(
            f"{self.base_url}/chat/completions", payload, self.api_key, self.timeout
        ):
            produced = True
            yield piece
        if not produced:
            raise LLMError("流式响应为空")

    def stream_chat(self, messages: list[dict[str, str]], temperature: float = 0.85,
                    max_tokens: int = 800):
        """任意 system/history 组合的流式对话（角色陪伴等场景用）。"""
        if not self.available:
            raise LLMError("未填写 API Key")
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        produced = False
        for piece in _stream_post(
            f"{self.base_url}/chat/completions", payload, self.api_key, self.timeout
        ):
            produced = True
            yield piece
        if not produced:
            raise LLMError("流式响应为空")

    def extract_events(self, chat_history: str) -> dict[str, Any]:
        """后台记录员：把本回合对话抽成事件与记忆增量。"""
        text = self.chat(
            [
                {"role": "system", "content": EXTRACT_HINT},
                {"role": "user", "content": chat_history[:6000]},
            ],
            temperature=0.1,
            max_tokens=900,
        )
        data = extract_json_block(text)
        if not isinstance(data.get("events"), list):
            data["events"] = []
        if not isinstance(data.get("memories"), list):
            data["memories"] = []
        return data

    def test_connection(self) -> tuple[bool, str]:
        try:
            reply = self.chat(
                [{"role": "user", "content": "只回复两个字：可用"}],
                temperature=0.0,
                max_tokens=8,
            )
            return True, f"连接成功（{self.model}）：{reply.strip()[:40]}"
        except LLMError as exc:
            return False, str(exc)
        except Exception as exc:  # noqa: BLE001 - 兜底，UI 不允许崩
            return False, f"未知错误：{exc}"


# --------------------------------------------------------------------------
# 离线连接器（无 Key 时的演示/验收通道）
# --------------------------------------------------------------------------
_MOVE_WORDS = ("走", "推门", "进", "上楼", "下楼", "离开", "跑向", "靠近", "坐下")
_ATTACK_WORDS = ("攻击", "砍", "刺", "打", "拔剑", "开火", "劈", "揍")
_TALK_WORDS = ("说", "问", "喊", "交谈", "告诉", "请求", "搭话", "嘟囔")
_INTERACT_WORDS = ("拿", "捡", "搜", "打开", "翻", "递给", "摸", "点", "检查")


class OfflineConnector(LLMConnector):
    """离线降级：规则叙事 + 关键词抽取，保证没有 Key 也能完整跑通闭环。"""

    def __init__(self) -> None:  # noqa: D107 - 不调用父类网络逻辑
        self.api_key = ""
        self.base_url = DEFAULT_BASE_URL
        self.model = "offline"
        self.timeout = 0.0

    @property
    def available(self) -> bool:
        return True

    def generate_narrative(self, prompt: str, context: str = "") -> str:
        hooks = [line for line in (context or "").splitlines() if line.strip().startswith("- ")]
        opening = "你握紧手边的火把，木门在身后吱呀合拢。" if "门" in prompt else "空气里有股陈年麦酒和湿木头的气味。"
        if any(w in prompt for w in _ATTACK_WORDS):
            body = "刀锋擦过桌角，酒馆里瞬间安静下来，几双眼睛在昏暗中盯住你。"
        elif any(w in prompt for w in _TALK_WORDS):
            body = "老板抬起眼皮，用抹布慢慢擦着杯子，等你把话说完。"
        elif any(w in prompt for w in _MOVE_WORDS):
            body = "脚下的木板发出轻微的响声，你向前挪了几步，视野开阔了一些。"
        else:
            body = "你停留在原地，打量着四周——吧台后有人在看你。"
        recall = ""
        if hooks:
            recall = "\n\n你依稀记得：" + hooks[0][2:]
        return f"（离线演示模式）{opening}{body}{recall}\n\n提示：填入 API Key 后，这里会换成真正的 DM 叙事。"

    def stream_narrative(self, prompt: str, context: str = ""):
        """离线流式：把规则叙事按标点切成小块吐出来，保证 UI 行为一致。"""
        text = self.generate_narrative(prompt, context)
        for piece in re.findall(r"[^，。！？；\n]+[，。！？；\n]?", text):
            if piece:
                yield piece

    def extract_events(self, chat_history: str) -> dict[str, Any]:
        player_line = ""
        for line in chat_history.splitlines():
            if line.startswith("玩家：") or line.startswith("玩家:"):
                player_line = line.split("：", 1)[-1].split(":", 1)[-1].strip()
        raw = player_line or chat_history[:80]
        if any(w in raw for w in _ATTACK_WORDS):
            action, target = "ATTACK", "bartender"
        elif any(w in raw for w in _TALK_WORDS):
            action, target = "TALK", "bartender"
        elif any(w in raw for w in _MOVE_WORDS):
            action, target = "MOVE", None
        else:
            action, target = "INTERACT", None

        events = [{
            "action_type": action,
            "actor_id": "player",
            "target_id": target,
            "summary": raw[:60],
            "payload": {"offline": True},
        }]
        if action == "MOVE" and "吧台" in raw:
            events[0]["move_to"] = "barzone"
        memories = [
            {"owner_id": "bartender", "subject_id": "player", "summary": f"那个外来客{raw[:40]}", "importance": 0.4},
            {"owner_id": "player", "subject_id": "tavern", "summary": f"我在酒馆里{raw[:40]}", "importance": 0.4},
        ]
        return {"events": events, "memories": memories}

    def test_connection(self) -> tuple[bool, str]:
        return True, "离线演示模式（未填写 API Key）"


def make_connector(api_key: str, base_url: str, model: str) -> LLMConnector:
    """有 Key 走在线，没 Key 走离线；任何构造异常都退化为离线。"""
    try:
        if (api_key or "").strip():
            return LLMConnector(api_key, base_url=base_url, model=model)
    except Exception:  # noqa: BLE001 - 构造失败不应阻断 UI
        pass
    return OfflineConnector()
