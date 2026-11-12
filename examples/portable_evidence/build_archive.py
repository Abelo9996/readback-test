#!/usr/bin/env python3
"""Build a deterministic archive from the explicit payload; never scans the author checkout."""
import argparse
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent
PREFIX = 'phantom-portable-evidence-2026-11-10-v2'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'dist' / (PREFIX + '.tar.gz'))
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('portable_checker', ROOT / 'check.py')
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    checker.verify_integrity()
    require_names = sorted((*checker.PAYLOAD, 'SHA256.json'))
    target = args.out.resolve()
    if target in {(ROOT / name).resolve() for name in require_names}:
        raise SystemExit('Refusing to overwrite a payload file.')
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w', format=tarfile.USTAR_FORMAT) as archive:
        for name in require_names:
            raw = (ROOT / name).read_bytes()
            entry = tarfile.TarInfo(PREFIX + '/' + name)
            entry.size, entry.mtime, entry.uid, entry.gid = len(raw), 0, 0, 0
            entry.uname = entry.gname = ''
            entry.mode = 0o755 if name.endswith('.py') else 0o644
            archive.addfile(entry, io.BytesIO(raw))
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('wb') as stream:
        # No filename/current-time header; stored DEFLATE blocks avoid zlib-version compression choices.
        with gzip.GzipFile(filename='', mode='wb', fileobj=stream, compresslevel=0, mtime=0) as zipped:
            zipped.write(data.getvalue())
    raw = target.read_bytes()
    print(json.dumps({'archive': target.name, 'bytes': len(raw),
                      'sha256': hashlib.sha256(raw).hexdigest(), 'members': len(require_names)}, indent=2))


if __name__ == '__main__':
    main()
