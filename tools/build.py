"""Build the patched asar: generate zh chunks -> patch bundles -> repack -> verify.

Usage: python tools/build.py
Assumes: app-extracted/ exists (tools/extract_asar.py), zh-CN.json exists.
Output: app-patched.asar next to this script.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = Path(os.environ.get(
    "VIBE_DESKTOP_DIR",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\le-chat-desktop"),
))
APP_ASAR = APP_DIR / "resources" / "app.asar"
OUT = ROOT / "app-patched.asar"


def run(cmd):
    print("+", " ".join(str(c) for c in cmd))
    r = subprocess.run(cmd, cwd=ROOT, shell=False)
    if r.returncode != 0:
        sys.exit(f"step failed: {cmd}")


def main():
    steps = [
        [sys.executable, "check_translation.py"],
        ["node", "tools/gen_chunks.js"],
        ["node", "tools/gen_spa_chunks.js"],
        [sys.executable, "tools/patch_bundles.py"],
        [sys.executable, "tools/verify_bundles.py"],
        [sys.executable, "tools/pack_asar.py", str(APP_ASAR), "app-extracted", str(OUT)],
        [sys.executable, "tools/verify_asar.py", str(OUT)],
    ]
    for cmd in steps:
        run(cmd)
    print(f"\nDone -> {OUT}")


if __name__ == "__main__":
    main()
