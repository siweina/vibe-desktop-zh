"""Patch the i18n wiring in the extracted bundles to register a zh locale.

Two patch points, each patched in both bundles:
  1. the LOCALES list          -> add "zh"
  2. the messageModules map    -> add "./messages/zh.json" -> zh-i18n chunk

Every patch is an exact-anchor replacement; the script fails loudly if an
anchor is not found or is found more than once (bundle layout changed).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXTRACTED = ROOT / "app-extracted"

MAIN = EXTRACTED / "out" / "main" / "desktop-main.js"


def _find_one(pattern: str) -> Path:
    assets = EXTRACTED / "out" / "renderer" / "assets"
    matches = sorted(assets.glob(pattern))
    if len(matches) != 1:
        raise SystemExit(f"expected exactly one {pattern} in renderer assets, found {len(matches)}: {[m.name for m in matches]}")
    return matches[0]


# Hashed bundle names change per release; discover them instead of hardcoding.
RENDERER = _find_one("provider-*.js")

# getNormalizedLocale: accept web-app enum form ("zhCN") and any zh-* as "zh".
# NOTE: the function's parameter is named locale2 in the main bundle but
# locale in the renderer bundle -- generate the patch per file.
def normalize_zh_patch(param: str):
    return (
        'if (languageCode === "pt") {\n    return "pt-BR";\n  }\n  return DEFAULT_LOCALE;',
        'if (languageCode === "pt") {\n    return "pt-BR";\n  }\n'
        f'  if ({param} === "zhCN" || languageCode === "zh") {{\n'
        '    return "zh";\n  }\n'
        '  return DEFAULT_LOCALE;',
    )

SPA = _find_one("spa-*.js")

SPA_PATCHES = [
    # SPA main catalog loader map
    (
        'createLoadTranslations(en, {',
        'createLoadTranslations(en, {\n'
        '  zh: () => __vitePreload(() => import("./zh-spa-main.js"), true ? [] : void 0, import.meta.url),',
    ),
    # SPA Shared catalog loader map
    (
        'createLoadTranslations(en$1, {',
        'createLoadTranslations(en$1, {\n'
        '  zh: () => __vitePreload(() => import("./zh-spa-shared.js"), true ? [] : void 0, import.meta.url),',
    ),
    # Guard: auth translations map has no zh entry -> fall back to defaults
    (
        'const localeMessages = localeWithMessages$1[locale];',
        'const localeMessages = localeWithMessages$1[locale] || {};',
    ),
    # Guard: aura translations map has no zh entry -> fall back to defaults
    (
        'const localeMessages = localeWithMessages[locale];',
        'const localeMessages = localeWithMessages[locale] || {};',
    ),
]

PATCHES = {
    MAIN: [
        # import map entry, main-process form
        (
            'Object.assign({ "./messages/ar.json"',
            'Object.assign({ '
            '"./messages/zh.json": () => Promise.resolve().then(() => require("./chunks/zh-i18n.js")), '
            '"./messages/ar.json"',
        ),
        # LOCALES list, multiline form
        ('  "uk",\n  "ko"\n];', '  "uk",\n  "ko",\n  "zh"\n];'),
        normalize_zh_patch("locale2"),
    ],
    RENDERER: [
        # import map entry, renderer form (Vite preload)
        (
            'Object.assign({ "./messages/ar.json"',
            'Object.assign({ '
            '"./messages/zh.json": () => __vitePreload(() => import("./zh-i18n.js"), true ? [] : void 0, import.meta.url), '
            '"./messages/ar.json"',
        ),
        # LOCALES list, single-line form
        (
            '["en", "fr", "de", "es", "pl", "it", "pt-BR", "ar", "nl", "uk", "ko"];',
            '["en", "fr", "de", "es", "pl", "it", "pt-BR", "ar", "nl", "uk", "ko", "zh"];',
        ),
        normalize_zh_patch("locale"),
        # Guard: mergeWithDefault crashes on undefined locale catalog (e.g. zh)
        (
            "function mergeWithDefault(defaultMessages, localeMessages) {",
            "function mergeWithDefault(defaultMessages, localeMessages) {\n"
            "  if (localeMessages == null) {\n    return defaultMessages;\n  }",
        ),
    ],
    SPA: SPA_PATCHES,
}


def main() -> int:
    ok = True
    for path, patches in PATCHES.items():
        src = path.read_text(encoding="utf-8")
        for old, new in patches:
            if new in src:
                print(f"skip [{path.name}] already patched: {old[:48]!r}")
                continue
            n = src.count(old)
            if n != 1:
                print(f"FAIL [{path.name}] anchor found {n}x: {old[:60]!r}")
                ok = False
                continue
            src = src.replace(old, new, 1)
            print(f"ok   [{path.name}] patched: {old[:48]!r}")
        path.write_text(src, encoding="utf-8", newline="")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
