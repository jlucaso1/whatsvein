#!/usr/bin/env python3
"""Seal a contract directory: MANIFEST.json + MANIFEST.sha256 over every
file recursively except the two manifests (the .sha256 includes the .json,
parcel-0 pattern). Usage: seal.py <contract_dir>"""
import hashlib, json, pathlib, sys

root = pathlib.Path(sys.argv[1]).resolve()
files = sorted(
    p for p in root.rglob("*")
    if p.is_file() and p.name not in ("MANIFEST.json", "MANIFEST.sha256")
)
entries = []
for p in files:
    data = p.read_bytes()
    entries.append({
        "path": str(p.relative_to(root)),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    })
manifest = {
    "contract": "parcel9",
    "oracle": {"repo": "oxidezap/whatsapp-rust",
               "commit": "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2",
               "crate": "wacore/appstate schemas, validation, processor, patch_decode"},
    "blood": "0.0.22",
    "rule": "every file under this directory recursively is listed here, except MANIFEST.json and MANIFEST.sha256 themselves; an unlisted file, a missing file, or a hash mismatch fails verification before any check runs",
    "file_count": len(entries),
    "total_bytes": sum(e["bytes"] for e in entries),
    "files": entries,
    "parcel": "parcel9",
    "checks": ["checks/run_checks.py"],
}
(root / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n")
lines = [f"{hashlib.sha256((root / 'MANIFEST.json').read_bytes()).hexdigest()}  MANIFEST.json"]
lines += [f"{e['sha256']}  {e['path']}" for e in entries]
(root / "MANIFEST.sha256").write_text("\n".join(lines) + "\n")
print(f"sealed {len(entries)} files, {manifest['total_bytes']} bytes")
