"""测试专用样例内容。

产品本身不带内置世界/模组/角色（只保留 D20 规则）；需要旧演示内容做回归的
模块（test_world / test_community / test_humanizer / test_d20）在 conftest 里临时把
备份的样例常量挂到 world_core 上，测试结束即恢复，不影响产品运行。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import world_core as wc  # noqa: E402


def _load_sample():
    path = Path(__file__).resolve().parent / "sample_world_source.py"
    spec = importlib.util.spec_from_file_location("_sample_world_source", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_sample_world_source"] = mod
    spec.loader.exec_module(mod)
    return mod


_SAMPLE_NAMES = (
    "WORLDS", "WORLD_INDEX", "WORLD_MAPS", "RULESETS", "MODULES",
    "CHARACTERS", "SCENE_OPENERS", "LOC_AMBIENT", "OFFLINE_NPC_LINES",
)
_SAMPLE_MODULES = {"test_world", "test_community", "test_humanizer", "test_d20", "test_memory_workbench"}


@pytest.fixture(autouse=True)
def _isolate_local_settings(tmp_path_factory, monkeypatch):
    """测试不读写真实用户目录的 settings.json（也不受该目录权限影响）。"""
    home = tmp_path_factory.mktemp("dnd-home")
    monkeypatch.setenv("DND_HOME", str(home))
    yield


@pytest.fixture(autouse=True)
def _sample_content(request, monkeypatch):
    if request.module.__name__.split(".")[-1] not in _SAMPLE_MODULES:
        yield
        return
    sample = _load_sample()
    for name in _SAMPLE_NAMES:
        monkeypatch.setattr(wc, name, getattr(sample, name))
    yield
