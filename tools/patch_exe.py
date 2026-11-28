"""Patch the ASAR-integrity hash embedded in Vibe.exe.

electron-builder embeds the SHA256 of app.asar's header JSON into the exe:
  [{"file":"resources\\\\app.asar","alg":"SHA256","value":"<64 hex>"}]
Electron validates the live asar header against this value at startup when the
EnableEmbeddedAsarIntegrityValidation fuse is on. This tool:
  1. computes sha256 of the ORIGINAL asar's header JSON and checks it matches
     the value currently embedded in the exe (sanity, aborts on mismatch)
  2. computes sha256 of the PATCHED asar's header JSON
  3. writes a copy of the exe with the embedded value replaced (same length)

Usage: python tools/patch_exe.py <orig.asar> <patched.asar> <Vibe.exe> <out.exe>
"""
import hashlib
import json
import re
import struct
import sys


def header_bytes(asar_path: str) -> bytes:
    with open(asar_path, "rb") as f:
        f.read(4)
        struct.unpack("<I", f.read(4))
        struct.unpack("<I", f.read(4))
        (json_len,) = struct.unpack("<I", f.read(4))
        return f.read(json_len)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    orig, patched, exe_in, exe_out = sys.argv[1:5]
    orig_hash = sha256_hex(header_bytes(orig))
    new_hash = sha256_hex(header_bytes(patched))

    exe = open(exe_in, "rb").read()
    pattern = rb'("file":"resources\\\\app\.asar","alg":"SHA256","value":")([0-9a-f]{64})(")'
    matches = list(re.finditer(pattern, exe))
    if len(matches) != 1:
        print(f"FAIL: expected exactly 1 embedded asar hash in exe, found {len(matches)}")
        return 1
    embedded = matches[0].group(2).decode()
    if embedded != orig_hash:
        print(f"FAIL: embedded hash {embedded} != sha256(orig header) {orig_hash}")
        print("      the exe does not correspond to the provided original asar")
        return 1

    out = exe[: matches[0].start(2)] + new_hash.encode() + exe[matches[0].end(2):]
    with open(exe_out, "wb") as f:
        f.write(out)
    print(f"ok  embedded hash: {embedded} -> {new_hash}")
    print(f"ok  wrote {exe_out} ({len(out)} bytes, size unchanged: {len(out) == len(exe)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
