"""Minimal ASAR archive extractor (no third-party deps).

Format: [UInt32 LE: header_size][header pickle][file data...]
Header pickle: [UInt32 LE: payload_len][JSON payload (padded to 4 bytes)]
JSON: {"files": {name: {"offset": str, "size": int} | {"files": {...}}}}
Offsets are strings relative to the start of the file data section.
"""
import json
import struct
import sys
from pathlib import Path


def read_header(f):
    f.seek(0)
    f.read(4)                                        # constant 4 (size prefix)
    (header_size,) = struct.unpack("<I", f.read(4))  # pickle total size, starts at offset 8
    (payload_len,) = struct.unpack("<I", f.read(4))  # pickle payload size
    (json_len,) = struct.unpack("<I", f.read(4))     # JSON length
    payload = f.read(json_len)
    return json.loads(payload), 8 + header_size


def extract(asar_path: str, out_dir: str):
    src = Path(asar_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with src.open("rb") as f:
        header, data_start = read_header(f)
        count = 0
        skipped = 0

        def walk(node, base: Path):
            nonlocal count, skipped
            files = node.get("files", {})
            for name, meta in files.items():
                target = base / name
                if "files" in meta:
                    target.mkdir(parents=True, exist_ok=True)
                    walk(meta, target)
                    continue
                size = meta["size"]
                if meta.get("unpacked"):
                    # File lives in <asar>.unpacked/, not in the archive
                    skipped += 1
                    continue
                if "offset" not in meta:
                    # Zero-byte file entry without an offset
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.touch()
                    count += 1
                    continue
                offset = int(meta["offset"])
                f.seek(data_start + offset)
                data = f.read(size)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                count += 1

        walk(header, out)
    print(f"extracted {count} files ({skipped} unpacked/skipped) -> {out}")


if __name__ == "__main__":
    extract(sys.argv[1], sys.argv[2])
