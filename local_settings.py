r"""本机设置：只存"记住我的 API Key"这类隐私开关，绝不进仓库、绝不上传。

落点：%USERPROFILE%\.dnd_memory_engine\settings.json（可用 DND_HOME 覆盖）
任何读写失败都收敛为"没有设置"，永不让界面崩。
"""

from __future__ import annotations

import json
import os
from pathlib import Path

SETTINGS_DIR_NAME = ".dnd_memory_engine"
API_KEY_FIELD = "api_key"
BASE_URL_FIELD = "base_url"
MODEL_FIELD = "model"
UI_FIELDS = {"ui_theme": ("cream", "contrast"),
             "ui_font": ("normal", "large"),
             "ui_motion": ("full", "reduce")}


def settings_dir() -> Path:
    override = os.environ.get("DND_HOME")
    if override:
        return Path(override)
    return Path.home() / SETTINGS_DIR_NAME


def settings_path() -> Path:
    return settings_dir() / "settings.json"


def _read_raw() -> dict:
    path = settings_path()
    try:
        if not path.exists():
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _write_raw(data: dict) -> bool:
    """原子写：先写固定临时文件再替换，避免写一半把设置写坏。

    不用 tempfile.mkstemp：在 Windows 上目录不可写但 os.access 误报可写时，
    mkstemp 会连续重试上万个随机名，把界面卡住。这里固定用同目录临时名，
    权限失败立即收敛为 False。
    """
    path = settings_path()
    tmp = path.with_name(path.name + "." + str(os.getpid()) + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except Exception:
        try:
            if tmp.exists():
                tmp.unlink()
        except Exception:
            pass
        return False


def load() -> dict:
    return _read_raw()


def _put(field: str, value: str) -> bool:
    data = _read_raw()
    if value:
        data[field] = value
    else:
        data.pop(field, None)
    return _write_raw(data)


def get_api_key() -> str:
    """优先级：环境变量 DND_API_KEY > 本机设置。"""
    env_key = os.environ.get("DND_API_KEY", "").strip()
    if env_key:
        return env_key
    return str(_read_raw().get(API_KEY_FIELD, "") or "").strip()


def set_api_key(api_key: str) -> bool:
    return _put(API_KEY_FIELD, (api_key or "").strip())


def clear_api_key() -> bool:
    return _put(API_KEY_FIELD, "")


def get_base_url() -> str:
    return str(_read_raw().get(BASE_URL_FIELD, "") or "").strip()


def set_base_url(base_url: str) -> bool:
    return _put(BASE_URL_FIELD, (base_url or "").strip())


def get_model() -> str:
    return str(_read_raw().get(MODEL_FIELD, "") or "").strip()


def set_model(model: str) -> bool:
    return _put(MODEL_FIELD, (model or "").strip())


def get_ui(field: str, default: str = "") -> str:
    """界面偏好：只认白名单取值，坏值回落到默认。"""
    allowed = UI_FIELDS.get(field)
    if not allowed:
        return default
    value = str(_read_raw().get(field, "") or "").strip()
    return value if value in allowed else default


def set_ui(field: str, value: str) -> bool:
    allowed = UI_FIELDS.get(field)
    if not allowed or value not in allowed:
        return False
    return _put(field, value)


def mask(secret: str) -> str:
    """sk-abcd...wxyz 这种形态，够自己确认、不够别人使用。"""
    text = (secret or "").strip()
    if not text:
        return ""
    if len(text) <= 8:
        return "*" * len(text)
    return text[:6] + "*" * max(4, len(text) - 10) + text[-4:]
