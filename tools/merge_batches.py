"""Merge batch translation outputs into the three translation catalogs.

Usage: python tools/merge_batches.py <batch_dir> <b1> <b2> ...

  <batch_dir>  directory holding <bN>-in.json (added/changed inputs) and <bN>-out.json
               (flat {dotted.path: zh} maps whose key set equals added|changed)

Key routing by first dotted segment: "Shared" -> spa-shared.json; a shell
namespace (from en.json) -> shell.json; anything else -> spa-main.json.
Removals are NOT handled here -- drop dead keys before merging (diff-*-removed.json).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def flat(o, p=""):
    r = {}
    if isinstance(o, dict):
        for k, v in o.items():
            r.update(flat(v, f"{p}.{k}" if p else k))
    else:
        r[p] = o
    return r


def set_path(cat, path, value):
    parts = path.split(".")
    cur = cat
    for pt in parts[:-1]:
        cur = cur.setdefault(pt, {})
    cur[parts[-1]] = value


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    bdir = ROOT / sys.argv[1]
    names = sys.argv[2:]
    shell_ns = set(json.loads((ROOT / "en.json").read_text(encoding="utf-8")).keys())

    targets = {
        "shell": json.loads((ROOT / "translations/shell.json").read_text(encoding="utf-8")),
        "spa-main": json.loads((ROOT / "translations/spa-main.json").read_text(encoding="utf-8")),
        "spa-shared": json.loads((ROOT / "translations/spa-shared.json").read_text(encoding="utf-8")),
    }

    applied = 0
    for n in names:
        inp = json.loads((bdir / f"{n}-in.json").read_text(encoding="utf-8"))
        out = json.loads((bdir / f"{n}-out.json").read_text(encoding="utf-8"))
        expected = set(inp["added"]) | set(inp["changed"])
        if set(out) != expected:
            missing = expected - set(out)
            extra = set(out) - expected
            sys.exit(f"FAIL {n}: key mismatch. missing={sorted(missing)[:5]} extra={sorted(extra)[:5]}")
        for path, zh in out.items():
            ns = path.split(".")[0]
            if ns == "Shared":
                tgt = "spa-shared"
            elif ns in shell_ns:
                tgt = "shell"
            else:
                tgt = "spa-main"
            set_path(targets[tgt], path, zh)
            applied += 1
        print(f"merged {n}: {len(out)} entries")

    for name, cat in targets.items():
        p = ROOT / f"translations/{name}.json"
        p.write_text(json.dumps(cat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {p} ({len(flat(cat))} strings)")
    print(f"total applied: {applied}")


if __name__ == "__main__":
    main()
