# -*- coding: utf-8 -*-
r"""Self-check for zh-CN.json against en.json.

Checks:
 1. zh-CN.json is valid UTF-8 (no BOM) and valid JSON.
 2. Recursive key-structure equality with en.json.
 3. Leaf string count (expected count from argv[3], or derived from EN).
 4. Placeholder structural comparison (ICU-aware): every simple {name}
    placeholder and every ICU {var, plural/select, ...} expression must appear
    in the same order, with the same variable names and branch keywords.
    (Branch *contents* are translated text and are compared only recursively.)
 5. Naive {\w+} regex set comparison, reported separately: the naive regex
    misreads ICU branch contents (e.g. English "one {uses}") as placeholders;
    such false positives are listed but do not fail the check when the
    ICU-aware comparison passes.
"""
import json, re, sys, io

EN = sys.argv[1] if len(sys.argv) > 1 else "en.json"
ZH = sys.argv[2] if len(sys.argv) > 2 else "translations/shell.json"
EXPECTED_COUNT = int(sys.argv[3]) if len(sys.argv) > 3 else None  # None -> derive from EN

def load(path):
    with open(path, "rb") as f:
        raw = f.read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    data = json.loads(raw.decode("utf-8"))
    return raw, bom, data

def leaves(d, prefix=""):
    out = []
    if isinstance(d, dict):
        for k in d:
            out.extend(leaves(d[k], (prefix + "." + k) if prefix else k))
    else:
        out.append((prefix, d))
    return out

NAIVE = re.compile(r"\{\w+\}")

def parse_branches(s):
    """Parse 'kw {content} kw {content}...' -> [(kw, content), ...]"""
    out, i, n = [], 0, len(s)
    while i < n:
        m = re.match(r"\s*(=?\w+)\s*\{", s[i:])
        if not m:
            break
        kw = m.group(1)
        start = i + m.end()
        depth, j = 1, start
        while j < n and depth:
            if s[j] == "{": depth += 1
            elif s[j] == "}": depth -= 1
            j += 1
        out.append((kw, s[start:j-1]))
        i = j
    if i < n and s[i:].strip():
        out.append(("__TRAILING__", s[i:]))
    return out

def parse_tokens(s):
    """Structural signature of a message string."""
    tokens, i, n = [], 0, len(s)
    while i < n:
        if s[i] == "{":
            depth, j = 1, i + 1
            while j < n and depth:
                if s[j] == "{": depth += 1
                elif s[j] == "}": depth -= 1
                j += 1
            inner = s[i+1:j-1]
            m = re.match(r"(\w+),\s*(\w+)\s*,", inner)
            if m and m.group(2) in ("plural", "select"):
                var, kind = m.group(1), m.group(2)
                branches = parse_branches(inner[m.end():])
                tokens.append(("icu", var, kind,
                               tuple((bk, tuple(parse_tokens(bc))) for bk, bc in branches)))
            else:
                tokens.append(("ph", inner))
            i = j
        else:
            i += 1
    return tuple(tokens)

def key_structure(a, b, prefix=""):
    errs = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in set(a) - set(b):
            errs.append("missing key in zh: " + (prefix + "." + k if prefix else k))
        for k in set(b) - set(a):
            errs.append("extra key in zh: " + (prefix + "." + k if prefix else k))
        for k in set(a) & set(b):
            errs.extend(key_structure(a[k], b[k], (prefix + "." + k) if prefix else k))
    elif isinstance(a, dict) or isinstance(b, dict):
        errs.append("type mismatch (dict vs leaf) at: " + prefix)
    return errs

def main():
    raw_en, bom_en, en = load(EN)
    raw_zh, bom_zh, zh = load(ZH)

    print("== encoding / JSON ==")
    print("en.json: valid JSON, BOM=%s" % bom_en)
    print("zh-CN.json: valid JSON, BOM=%s (must be False)" % bom_zh)

    print("\n== key structure ==")
    errs = key_structure(en, zh)
    if errs:
        for e in errs: print("  " + e)
    print("key structure equal: %s" % (not errs))

    lv_en = leaves(en)
    lv_zh = leaves(zh)
    print("\n== leaf string count ==")
    print("en.json: %d strings" % len(lv_en))
    print("zh-CN.json: %d strings" % len(lv_zh))
    expected = EXPECTED_COUNT if EXPECTED_COUNT is not None else len(lv_en)
    count_ok = len(lv_en) == len(lv_zh) == expected
    print("count matches %d: %s" % (expected, count_ok))

    print("\n== placeholder structure (ICU-aware) ==")
    bad = []
    zh_dict = dict(lv_zh)
    for path, en_val in lv_en:
        zh_val = zh_dict.get(path)
        if parse_tokens(en_val) != parse_tokens(zh_val):
            bad.append((path, en_val, zh_val))
    for p, ev, zv in bad:
        print("  MISMATCH %s\n    en: %r\n    zh: %r" % (p, ev, zv))
    print("ICU-aware placeholder structure OK: %d/%d" % (len(lv_en) - len(bad), len(lv_en)))

    print("\n== naive {\\w+} regex set comparison (informational) ==")
    naive_diff = []
    for path, en_val in lv_en:
        zh_val = zh_dict.get(path)
        se, sz = set(NAIVE.findall(en_val)), set(NAIVE.findall(zh_val))
        if se != sz:
            naive_diff.append((path, sorted(se), sorted(sz)))
    for p, se, sz in naive_diff:
        print("  DIFF %s\n    en tokens: %s\n    zh tokens: %s" % (p, se, sz))
    print("naive regex equal: %d/%d strings" % (len(lv_en) - len(naive_diff), len(lv_en)))

    ok = (not bom_zh) and (not errs) and count_ok and (len(bad) == 0)
    print("\n== RESULT: %s ==" % ("PASS" if ok else "FAIL"))
    sys.exit(0 if ok else 1)

main()
