"""Append classes.dex to the aapt2-produced base.apk and verify the archive.

Reads/writes paths relative to this script so it works from any current directory
and after cloning the repository anywhere.
"""
from pathlib import Path
import shutil
import zipfile

android_root = Path(__file__).resolve().parents[1]
build = android_root / "build"
base = build / "base.apk"
dex = build / "classes.dex"
out = build / "unaligned.apk"

if not base.exists():
    raise SystemExit(f"missing {base}; run aapt2 link first")
if not dex.exists():
    raise SystemExit(f"missing {dex}; run d8 first")

shutil.copyfile(base, out)
with zipfile.ZipFile(out, "a", zipfile.ZIP_DEFLATED) as z:
    z.write(dex, "classes.dex")
with zipfile.ZipFile(out) as z:
    names = z.namelist()
    print("entries", len(names), "has_dex", "classes.dex" in names,
          "size", out.stat().st_size)
    print("testzip", z.testzip())
