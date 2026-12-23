#!/usr/bin/env python3
"""Regenerate MANIFEST.json + MANIFEST.sha256 over this contract directory.

Every file recursively is listed except the two manifests themselves in the
JSON; MANIFEST.sha256 also lists MANIFEST.json and excludes itself.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ORACLE_COMMIT = "136e9795b80968cf21ddf5523b270d30cf7e67bc"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if rel in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        files.append({"path": rel, "bytes": path.stat().st_size, "sha256": sha256(path)})
    manifest = {
        "contract": "parcel3",
        "oracle": {
            "repo": "oxidezap/whatsapp-rust",
            "commit": ORACLE_COMMIT,
            "crate": "wacore/libsignal (engine + core keys)",
        },
        "blood": "0.0.19",
        "rule": (
            "every file under this directory recursively is listed here, except "
            "MANIFEST.json and MANIFEST.sha256 themselves; an unlisted file, a "
            "missing file, or a hash mismatch fails verification before any "
            "check runs"
        ),
        "file_count": len(files),
        "total_bytes": sum(f["bytes"] for f in files),
        "files": files,
    }
    (root / "MANIFEST.json").write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    lines = []
    all_files = files + [
        {
            "path": "MANIFEST.json",
            "sha256": sha256(root / "MANIFEST.json"),
        }
    ]
    for entry in sorted(all_files, key=lambda e: e["path"]):
        lines.append(f"{entry['sha256']}  {entry['path']}")
    (root / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"sealed {len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
