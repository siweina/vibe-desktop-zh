"""Diff an old vs new English catalog for one dictionary -> added/changed/removed lists.

Usage: python tools/diff_en.py <name> <old.json> <new.json>

Writes diff-<name>-added.json / -changed.json / -removed.json next to the catalogs
(flat dotted-path maps). Use it after a Vibe update, with the previous version's
extracted English as <old.json>, to scope the translation work.
"""
import json
import sys
from pathlib import Path


def flatten(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else k))
    else:
        out[prefix] = obj
    return out


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    name, old_path, new_path = sys.argv[1:4]
    old = flatten(json.loads(Path(old_path).read_text(encoding="utf-8")))
    new = flatten(json.loads(Path(new_path).read_text(encoding="utf-8")))

    added = {k: v for k, v in new.items() if k not in old}
    removed = {k: v for k, v in old.items() if k not in new}
    changed = {k: (old[k], new[k]) for k in old if k in new and old[k] != new[k]}

    Path(f"diff-{name}-added.json").write_text(
        json.dumps(added, ensure_ascii=False, indent=1), encoding="utf-8")
    Path(f"diff-{name}-changed.json").write_text(
        json.dumps({k: {"old": v[0], "new": v[1]} for k, v in changed.items()},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    if removed:
        Path(f"diff-{name}-removed.json").write_text(
            json.dumps(removed, ensure_ascii=False, indent=1), encoding="utf-8")

    for label, d in (("added", added), ("changed", changed), ("removed", removed)):
        ns = {}
        for k in d:
            ns[k.split(".")[0]] = ns.get(k.split(".")[0], 0) + 1
        by_ns = ", ".join(f"{k}:{v}" for k, v in sorted(ns.items(), key=lambda x: -x[1]))
        print(f"{name}: {label} {len(d)}" + (f"  ({by_ns})" if d else ""))


if __name__ == "__main__":
    main()
