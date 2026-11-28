"""Insert temporary debug probes into the patched main bundle.

Probe 1: log every get-locale IPC call (which window asked, what was returned).
Probe 2: log every protocol request whose path mentions zh-i18n (the renderer
         trying to load our locale chunk, and how the URL looks).

Both write via electron-log into logs/main.log with a [probe] prefix so they
are easy to filter. REMOVE for release builds (see build.py: probes are only
inserted when this script is run explicitly).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAIN = ROOT / "app-extracted" / "out" / "main" / "desktop-main.js"

PROBE_GET_LOCALE = (
    'main.ipcMain.handle(I18nChannels.GET_LOCALE, () => {\n    return getCurrentLocale();\n  });',
    'main.ipcMain.handle(I18nChannels.GET_LOCALE, (event) => {\n'
    '    const localeResult = getCurrentLocale();\n'
    '    try { log$1("Probe").info(`[probe] get-locale from ${event.senderFrame?.url ?? "?"} -> ${localeResult}`); } catch (e) {}\n'
    '    return localeResult;\n'
    '  });',
)

PROBE_ASSET = (
    '    const url = new URL(request2.url);\n    if (!isAppProtocolURL(url)) {',
    '    const url = new URL(request2.url);\n'
    '    if (url.pathname.includes("zh-i18n") || url.pathname.includes("messages/zh")) {\n'
    '      try { log$1("Probe").info(`[probe] asset request: ${request2.url}`); } catch (e) {}\n'
    '    }\n'
    '    if (!isAppProtocolURL(url)) {',
)


def main() -> int:
    src = MAIN.read_text(encoding="utf-8")
    ok = True
    for old, new in (PROBE_GET_LOCALE, PROBE_ASSET):
        if new in src:
            print("skip: probe already present")
            continue
        n = src.count(old)
        if n != 1:
            print(f"FAIL: probe anchor found {n}x: {old[:60]!r}")
            ok = False
            continue
        src = src.replace(old, new, 1)
        print(f"ok: probe inserted: {old[:50]!r}")
    MAIN.write_text(src, encoding="utf-8", newline="")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
