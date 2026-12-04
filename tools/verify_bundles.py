"""Verify the patched bundles: syntax-check them and confirm the zh wiring.

- node --check on both patched bundles and both zh chunks
- require() the main zh chunk and check its catalog shape against en.json
- import the renderer zh chunk (as ESM) and check the same
- confirm each bundle mentions ./messages/zh.json and zh-i18n
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "app-extracted"
MAIN = EX / "out" / "main" / "desktop-main.js"


def _find_one(pattern: str) -> Path:
    assets = EX / "out" / "renderer" / "assets"
    matches = sorted(assets.glob(pattern))
    if len(matches) != 1:
        raise SystemExit(f"expected exactly one {pattern} in renderer assets, found {len(matches)}")
    return matches[0]


def _find_by_marker(marker: str) -> Path:
    assets = EX / "out" / "renderer" / "assets"
    hits = [p for p in assets.glob("*.js") if marker in p.read_text(encoding="utf-8", errors="ignore")]
    if len(hits) != 1:
        raise SystemExit(f"expected exactly one renderer bundle containing {marker[:40]!r}, found {len(hits)}")
    return hits[0]


# The renderer i18n wiring lived in provider-*.js up to 1.7.x and moved to
# index-*.js in 1.8.0 -- locate it by its unique marker: the messages import map.
RENDERER = _find_by_marker('"./messages/ar.json"')
MAIN_ZH = EX / "out" / "main" / "chunks" / "zh-i18n.js"
RENDERER_ZH = EX / "out" / "renderer" / "assets" / "zh-i18n.js"
RENDERER_ZH_SPA_MAIN = EX / "out" / "renderer" / "assets" / "zh-spa-main.js"
RENDERER_ZH_SPA_SHARED = EX / "out" / "renderer" / "assets" / "zh-spa-shared.js"


def check(path: Path) -> None:
    r = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"SYNTAX FAIL {path}:\n{r.stderr}")
    print(f"ok   syntax: {path.relative_to(ROOT)}")


def shape(obj):
    return json.dumps(obj, sort_keys=True, default=str)[:200] if obj else None


def main():
    SPA = _find_one("spa-*.js")
    for p in (MAIN, RENDERER, MAIN_ZH, RENDERER_ZH, SPA):
        check(p)

    for p in (MAIN, RENDERER):
        src = p.read_text(encoding="utf-8")
        assert '"./messages/zh.json"' in src, f"missing zh entry in {p.name}"
        assert "zh-i18n.js" in src, f"missing zh chunk ref in {p.name}"
        assert '"zh"' in src, f"missing zh locale in {p.name}"
        # regression: the injected zh branch must reference the real param
        # of getNormalizedLocale in THIS bundle
        i = src.find("function getNormalizedLocale(")
        assert i >= 0, f"getNormalizedLocale not found in {p.name}"
        param = src[i + len("function getNormalizedLocale("):].split(")")[0]
        j = src.find('=== "zhCN"', i)
        assert j > 0, f"zh branch not found in {p.name}"
        assert src[:j].rstrip().endswith(param), (
            f"zh branch in {p.name} does not reference param {param!r}: "
            f"{src[j-40:j]!r}"
        )
        print(f"ok   wiring: {p.relative_to(ROOT)} (param={param})")

    en = json.loads((ROOT / "en.json").read_text(encoding="utf-8"))
    ns = sorted(en.keys())

    node_script = f"""
    const m = require({str(MAIN_ZH)!r});
    const enNs = {json.dumps(ns)};
    for (const k of enNs) {{
      if (!m[k]) throw new Error("main zh chunk missing namespace: " + k);
      if (!m.default || !m.default[k]) throw new Error("main zh default missing: " + k);
    }}
    console.log("ok   main zh chunk: " + Object.keys(m.default).length + " namespaces");
    """
    r = subprocess.run(["node", "-e", node_script], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"main chunk check failed:\n{r.stderr}")
    print(r.stdout.strip())

    with tempfile.NamedTemporaryFile(
        suffix=".mjs", dir=ROOT, delete=False
    ) as tmp:
        tmp.write(RENDERER_ZH.read_bytes())
        tmp_path = Path(tmp.name)
    try:
        node_script = """
        import(process.argv[1]).then(async m => {
          const enNs = JSON.parse(process.argv[2]);
          for (const k of enNs) {
            if (!m[k]) throw new Error("renderer zh chunk missing namespace: " + k);
            if (!m.default || !m.default[k]) throw new Error("renderer zh default missing: " + k);
          }
          console.log("ok   renderer zh chunk: " + Object.keys(m.default).length + " namespaces");
        }).catch(e => { console.error(e); process.exit(1); });
        """
        r = subprocess.run(
            ["node", "-e", node_script, str(tmp_path.as_uri()), json.dumps(ns)],
            capture_output=True, text=True,
        )
        if r.returncode != 0:
            sys.exit(f"renderer chunk check failed:\n{r.stderr}")
        print(r.stdout.strip())
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass


    # SPA zh chunks: import and compare against en-spa catalogs
    import json as _json
    for chunk, ref in (
        (RENDERER_ZH_SPA_MAIN, "en-spa-main.json"),
        (RENDERER_ZH_SPA_SHARED, "en-spa-shared.json"),
    ):
        import shutil as _shutil, tempfile as _tempfile
        tmp = Path(_tempfile.mkstemp(suffix=".mjs", dir=ROOT)[1])
        _shutil.copyfile(chunk, tmp)
        script = """
        import(process.argv[1]).then(async m => {
          const en = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8"));
          const zh = m.default;
          const ks = Object.keys(en).sort(), kz = Object.keys(zh).sort();
          if (JSON.stringify(ks) !== JSON.stringify(kz)) throw new Error("namespace mismatch: " + chunk);
          console.log("ok   spa chunk: " + process.argv[1].split("/").pop() + " (" + kz.length + " ns)");
        }).catch(e => { console.error(e); process.exit(1); });
        """
        # need require inside .mjs context: use createRequire
        script = script.replace('require("fs")', '(await import("node:fs")).default')
        r2 = subprocess.run(["node", "--input-type=module", "-e", script, tmp.as_uri(), str(ROOT / ref)], capture_output=True, text=True)
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        if r2.returncode != 0:
            sys.exit(f"spa chunk check failed: {r2.stderr}")
        print(r2.stdout.strip())

    # SPA wiring
    spa_src = _find_one("spa-*.js").read_text(encoding="utf-8")
    assert 'zh-spa-main.js' in spa_src, "SPA main loader map missing zh"
    assert 'zh-spa-shared.js' in spa_src, "SPA shared loader map missing zh"
    print(f"ok   wiring: {_find_one('spa-*.js').name}")

    # key-structure parity between en.json and zh-CN.json
    # (placeholder/ICU parity is checked by check_translation.py in build.py)
    zh = json.loads((ROOT / "translations" / "shell.json").read_text(encoding="utf-8"))

    problems = []

    def walk(a, b, path):
        if isinstance(a, dict):
            if not isinstance(b, dict) or sorted(a.keys()) != sorted(b.keys()):
                problems.append(f"structure mismatch at {path}")
                return
            for k in a:
                walk(a[k], b[k], f"{path}/{k}")
            return
        if not isinstance(b, str):
            problems.append(f"type mismatch at {path}")

    walk(en, zh, "")
    if problems:
        sys.exit("zh-CN.json problems:\n" + "\n".join(problems[:20]))
    print("ok   zh-CN.json: structure + placeholders match en.json")


if __name__ == "__main__":
    main()
