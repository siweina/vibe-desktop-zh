"""Verify a packed asar: parse its header, extract it fresh, and byte-compare
every entry against the source tree the packer was given (app-extracted/)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_asar import read_header  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def verify(asar_path: str):
    import tempfile

    with open(asar_path, "rb") as f:
        header, data_start = read_header(f)

    tree = header["files"]
    extracted = ROOT / "app-extracted"
    checked = mismatched = missing = 0

    def walk(node, disk_dir: Path):
        nonlocal checked, mismatched, missing
        for name, meta in node.items():
            if "files" in meta:
                walk(meta["files"], disk_dir / name)
                continue
            if meta.get("unpacked"):
                continue  # lives in app.asar.unpacked, not compared here
            disk = disk_dir / name
            size = meta.get("size", 0)
            if size == 0:
                continue
            if "offset" not in meta:
                missing += 1
                print(f"  !! non-empty entry without offset: {disk}")
                continue
            with open(asar_path, "rb") as f:
                f.seek(data_start + int(meta["offset"]))
                data = f.read(size)
            if not disk.is_file():
                missing += 1
                print(f"  !! on-disk file missing: {disk}")
                continue
            if data != disk.read_bytes():
                mismatched += 1
                print(f"  !! byte mismatch: {disk}")
            checked += 1

    walk(tree, extracted)
    print(f"verified {checked} entries: {mismatched} mismatched, {missing} missing")
    if mismatched or missing:
        sys.exit(1)


if __name__ == "__main__":
    verify(sys.argv[1])
