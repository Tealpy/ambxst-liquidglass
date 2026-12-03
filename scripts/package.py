#!/usr/bin/env python3
"""Build a versioned, reproducible release ZIP from this source tree."""
import hashlib
import json
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parents[1]
version = (root / "VERSION").read_text().strip()
assert version == json.loads((root / "mod/ambxst.mod.json").read_text())["version"]
prefix = "ambxst-liquidglass-" + version
dist = root / "dist"
dist.mkdir(exist_ok=True)
files = sorted(p for p in root.rglob("*") if p.is_file()
               and p != root / "SHA256SUMS"
               and not any(part in {".git", "dist", "__pycache__", ".venv", ".pytest_cache"} for part in p.relative_to(root).parts)
               and p.suffix not in {".pyc", ".pyo", ".so", ".o"})
archive = dist / (prefix + ".zip")
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as output:
    entries = [(p.relative_to(root).as_posix(), p.read_bytes()) for p in files]
    checksums = "".join(hashlib.sha256(data).hexdigest() + "  " + name + "\n" for name, data in entries)
    for name, data in entries + [("SHA256SUMS", checksums.encode())]:
        entry = zipfile.ZipInfo(prefix + "/" + name, date_time=(2026, 12, 2, 0, 0, 0))
        entry.compress_type = zipfile.ZIP_DEFLATED
        entry.external_attr = 0o100644 << 16
        output.writestr(entry, data)
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
(dist / "SHA256SUMS").write_text(digest + "  " + archive.name + "\n")
with zipfile.ZipFile(archive) as check:
    assert check.testzip() is None
print(archive)
print(digest)
