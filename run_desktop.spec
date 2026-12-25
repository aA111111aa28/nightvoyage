# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：把 Streamlit 应用打成双击即用的 exe。

用法（在仓库根目录、.venv311 下）：
    .\.venv311\Scripts\python.exe -m PyInstaller --noconfirm --clean run_desktop.spec
产物：dist/夜航世界书/夜航世界书.exe
"""

from PyInstaller.utils.hooks import collect_all, copy_metadata

datas = [
    ("app_world.py", "."),
    ("world_core.py", "."),
    ("community.py", "."),
    ("world_audit.py", "."),
    ("humanizer.py", "."),
    ("llm_connector.py", "."),
    ("local_settings.py", "."),
    ("content_forge.py", "."),
    ("guide_content.py", "."),
    ("conversations.py", "."),
    ("script_store.py", "."),
    ("world_map.py", "."),
    (".streamlit", ".streamlit"),
    ("src", "src"),
    ("docs/world/art/ui", "docs/world/art/ui"),
    ("docs/world/art/cover", "docs/world/art/cover"),
    ("static", "static"),
]
binaries = []
hiddenimports = []

for pkg in ("streamlit", "altair", "pyarrow", "pandas", "pydantic", "watchdog", "webview", "pythonnet", "clr_loader", "pypdf"):
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    except Exception:  # noqa: BLE001 - 可选包缺失不阻断打包
        continue
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

for meta in ("streamlit", "pyarrow", "pydantic", "pywebview", "pythonnet", "pypdf"):
    try:
        datas += copy_metadata(meta)
    except Exception:  # noqa: BLE001
        pass

a = Analysis(
    ["run_desktop.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["matplotlib", "tkinter", "PIL.ImageQt"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="夜航世界书",
    debug=False,
    strip=False,
    upx=False,
    console=False,  # 隐藏命令行黑窗
    icon="static/world/app.ico",
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="夜航世界书",
)