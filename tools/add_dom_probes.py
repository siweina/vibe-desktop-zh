"""Insert visible DOM-banner probes into the patched renderer bundles.

Each probe appends a fixed, bright banner at the top of the window with the
trace text, so the failure is visible without devtools. Three probes:
  1. provider loadInitialState success  -> "OK:<locale>(<keys>)"
  2. provider loadInitialState catch    -> "FAIL:<error message>"
  3. spa loadSpaMessages success        -> "SPA:<locale>(<namespaces>)"

Run AFTER tools/build.py (on the patched app-extracted tree), BEFORE packing.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BANNER = (
    'try { let d = document.getElementById("__dbg"); if (!d) { d = document.createElement("div");'
    ' d.id = "__dbg"; d.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:2147483647;'
    'background:#e91e63;color:#fff;font:14px monospace;padding:6px;white-space:pre-wrap;";'
    '(document.body || document.documentElement).appendChild(d); }'
    ' d.textContent = (d.textContent + " " + %s).trim(); } catch (e) {}'
)

PROBES = {
    ROOT / "app-extracted/out/renderer/assets/provider-2XM3BqTp.js": [
        (
            "const messages = await messageLoader(normalized);",
            "const messages = await messageLoader(normalized);\n    "
            + (BANNER % '"OK:" + normalized + "(" + (messages ? Object.keys(messages).length : "?") + ")"'),
        ),
        (
            '} catch {\n    const messages = await messageLoader("en");',
            '} catch (probeError) {\n    '
            + (BANNER % '"FAIL:" + String((probeError && probeError.message) || probeError).slice(0, 160)')
            + '\n    const messages = await messageLoader("en");',
        ),
    ],
    ROOT / "app-extracted/out/renderer/assets/spa-CZmKnV2m.js": [
        (
            "  return deepmerge(desktop, app);\n};",
            "  const mergedSpa = deepmerge(desktop, app);\n  "
            + (BANNER % '"SPA:" + locale + "(" + Object.keys(mergedSpa || {}).length + ")"')
            + "\n  return mergedSpa;\n};",
        ),
    ],
}


def main() -> int:
    ok = True
    for path, patches in PROBES.items():
        src = path.read_text(encoding="utf-8")
        for old, new in patches:
            n = src.count(old)
            if n != 1:
                print(f"FAIL [{path.name}] probe anchor found {n}x: {old[:60]!r}")
                ok = False
                continue
            src = src.replace(old, new, 1)
            print(f"ok   [{path.name}] probe inserted")
        path.write_text(src, encoding="utf-8", newline="")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
