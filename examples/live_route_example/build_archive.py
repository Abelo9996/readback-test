#!/usr/bin/env python3
"""Build only the explicit standalone payload, with deterministic archive metadata."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent
PREFIX = "phantom-live-route-v1-2026-11-12"
PAYLOAD = ("run.py", "test_controls.py", "README.md", "NOTICE.md", "LICENSE", "build_archive.py")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve() in {(ROOT / name).resolve() for name in PAYLOAD}:
        raise SystemExit("Refusing to overwrite an input")
    files = {name: (ROOT / name).read_bytes() for name in PAYLOAD}
    manifest = {name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                for name, data in files.items()}
    files["SHA256.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, data in sorted(files.items()):
            entry = tarfile.TarInfo(PREFIX + "/" + name)
            entry.size, entry.mtime, entry.uid, entry.gid = len(data), 0, 0, 0
            entry.uname = entry.gname = ""
            entry.mode = 0o755 if name.endswith(".py") else 0o644
            archive.addfile(entry, io.BytesIO(data))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("wb") as stream:
        with gzip.GzipFile(filename="", fileobj=stream, mode="wb", compresslevel=0, mtime=0) as zipped:
            zipped.write(buffer.getvalue())
    raw = args.out.read_bytes()
    print(json.dumps({"archive": str(args.out), "sha256": hashlib.sha256(raw).hexdigest(),
                      "bytes": len(raw), "members": len(files)}, indent=2))


if __name__ == "__main__":
    main()
