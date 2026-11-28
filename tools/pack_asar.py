"""Repack the extracted tree into a valid ASAR archive.

Reuses the ORIGINAL asar's header tree so that every original entry keeps its
metadata (unpacked flags, executable flags, ...). Files found on disk replace
the archived content; files new on disk are added. Stale per-file integrity
hashes are dropped (the app binary carries no asar-integrity fuse, so nothing
validates them).

Header layout (mirrors what the extractor parses):
  [UInt32 4][UInt32 header_size B][UInt32 payload_size C][UInt32 json_len D][json][pad]
  header_size B counts the pickle starting at offset 8: B = 4 + C
  payload     = [UInt32 json_len D][json bytes][pad to 4]
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

BLOCK_SIZE = 4194304  # 4 MiB, matches @electron/asar's per-file integrity


def file_integrity(data: bytes) -> dict:
    """Per-file integrity metadata in @electron/asar's format."""
    n_blocks = max(1, (len(data) + BLOCK_SIZE - 1) // BLOCK_SIZE)
    blocks = [
        hashlib.sha256(data[i * BLOCK_SIZE : (i + 1) * BLOCK_SIZE]).hexdigest()
        for i in range(n_blocks)
    ]
    return {
        "algorithm": "SHA256",
        "hash": hashlib.sha256(data).hexdigest(),
        "blockSize": BLOCK_SIZE,
        "blocks": blocks,
    }


def read_header(f):
    f.seek(0)
    f.read(4)
    (header_size,) = struct.unpack("<I", f.read(4))
    (payload_len,) = struct.unpack("<I", f.read(4))
    (json_len,) = struct.unpack("<I", f.read(4))
    payload = f.read(json_len)
    return json.loads(payload), 8 + header_size


def pack(orig_asar: str, extracted_dir: str, out_path: str):
    extracted = Path(extracted_dir)
    with open(orig_asar, "rb") as f:
        header, _ = read_header(f)
    tree = header["files"]
    blobs = []  # (bytes,) in order
    cursor = 0
    added = replaced = kept = 0

    def walk(node, disk_dir: Path):
        nonlocal cursor, added, replaced, kept
        for name, meta in node.items():
            disk_path = disk_dir / name
            if "files" in meta:
                if not disk_path.is_dir():
                    # keep dir entry as-is; no disk counterpart needed
                    pass
                walk(meta["files"], disk_path)
                continue
            new_meta = {k: v for k, v in meta.items() if k not in ("offset", "size", "integrity")}
            if meta.get("unpacked"):
                # content lives in <asar>.unpacked; entry unchanged
                kept += 1
                node[name] = meta
                continue
            if not disk_path.is_file():
                if meta.get("size", 0) == 0 and "offset" not in meta:
                    node[name] = new_meta  # empty file entry
                    kept += 1
                    continue
                raise FileNotFoundError(f"missing file in extraction: {disk_path}")
            data = disk_path.read_bytes()
            new_meta["size"] = len(data)
            new_meta["offset"] = str(cursor)
            new_meta["integrity"] = file_integrity(data)
            blobs.append(data)
            cursor += len(data)
            node[name] = new_meta
            replaced += 1

    walk(tree, extracted)

    # add files that are new on disk (e.g. injected zh-i18n chunks)
    known = set()

    def collect(node, disk_dir: Path):
        for name, meta in node.items():
            if "files" in meta:
                collect(meta["files"], disk_dir / name)
            else:
                known.add((disk_dir / name).resolve())

    collect(tree, extracted)

    for p in sorted(extracted.rglob("*")):
        if not p.is_file():
            continue
        rp = p.resolve()
        if rp in known:
            continue
        rel = p.relative_to(extracted)
        node = tree
        for part in rel.parts[:-1]:
            node = node.setdefault(part, {}).setdefault("files", {})
        data = p.read_bytes()
        node[rel.parts[-1]] = {"size": len(data), "offset": str(cursor), "integrity": file_integrity(data)}
        blobs.append(data)
        cursor += len(data)
        added += 1
        print(f"  added: {rel.as_posix()}")

    header_json = json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    pad = (4 - len(header_json) % 4) % 4
    payload_len = 4 + len(header_json) + pad
    header_size = 4 + payload_len

    with open(out_path, "wb") as out:
        out.write(struct.pack("<I", 4))
        out.write(struct.pack("<I", header_size))
        out.write(struct.pack("<I", payload_len))
        out.write(struct.pack("<I", len(header_json)))
        out.write(header_json)
        out.write(b"\x00" * pad)
        for b in blobs:
            out.write(b)

    print(
        f"packed {replaced} files ({kept} kept/unpacked, {added} added), "
        f"data {cursor / 1e6:.1f} MB -> {out_path}"
    )


if __name__ == "__main__":
    pack(sys.argv[1], sys.argv[2], sys.argv[3])
