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
# The renderer i18n wiring lived in provider-*.js up to 1.7.x and moved to the
# index-*.js bundle in 1.8.0 -- find it by its unique marker: the messages
# import map. Fail if the marker is missing or ambiguous.
def _find_renderer() -> Path:
    assets = EXTRACTED / "out" / "renderer" / "assets"
    marker = '"./messages/ar.json"'
    hits = [p for p in assets.glob("*.js") if marker in p.read_text(encoding="utf-8", errors="ignore")]
    if len(hits) != 1:
        raise SystemExit(f"expected exactly one renderer bundle with the messages import map, found {len(hits)}: {[p.name for p in hits]}")
    return hits[0]


RENDERER = _find_renderer()

# getNormalizedLocale: accept web-app enum form ("zhCN") and any zh-* as "zh".
# The function's parameter is bundler-renamed per scope (locale2 in 1.7 main,
# locale in 1.8 main/renderer) -- discover it from the bundle instead of
# hardcoding, so the injected branch always references the real param.
def normalize_zh_patch_for(src: str):
    i = src.find("function getNormalizedLocale(")
    if i < 0:
        raise SystemExit("getNormalizedLocale not found while building the zh branch patch")
    param = src[i + len("function getNormalizedLocale("):].split(")")[0]
    old = (
        'if (languageCode === "pt") {\n    return "pt-BR";\n  }\n  return DEFAULT_LOCALE;'
    )
    new = (
        'if (languageCode === "pt") {\n    return "pt-BR";\n  }\n'
        f'  if ({param} === "zhCN" || languageCode === "zh") {{\n'
        '    return "zh";\n  }\n'
        '  return DEFAULT_LOCALE;'
    )
    return old, new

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
        normalize_zh_patch_for,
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
        normalize_zh_patch_for,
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
        for patch in patches:
            old, new = patch(src) if callable(patch) else patch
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
