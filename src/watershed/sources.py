"""Immutable, checksum-pinned December 18, 2026 source pulls."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import urllib.request

VINTAGE = "2026-12-18"
SOURCES = {
    "fwtw_data.csv": ("https://www.federalreserve.gov/releases/efa/fwtw_data.csv",
                      "b4cdd85bff71c14befdb8938d3a7c1393e700c3b77ba53d7c93bdce888bea88c"),
    "dfa.zip": ("https://www.federalreserve.gov/releases/z1/dataviz/download/zips/dfa.zip",
                "94a3b1a4510c0d525d34a959f995f9274dff377e7129087937c6a5cfa4aae4b8"),
    "fwtw_templates.xlsx": ("https://www.federalreserve.gov/releases/efa/fwtw_templates.xlsx",
                            "0e3be4ab78cda3a91a07919b771e15307da86d1de4848f36b908989530adb3e9"),
}

def sha256(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else _hash(f)

def _hash(f):
    h = hashlib.sha256()
    for block in iter(lambda: f.read(1024*1024), b""):
        h.update(block)
    return h.hexdigest()

def acquire(root, offline=False):
    """Prevent a revised current-release URL from masquerading as the pinned vintage."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    manifest_path = root / "manifest.json"
    prior = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    manifest = {}
    for name, (url, expected) in SOURCES.items():
        path = root / name
        if not path.exists():
            if offline:
                raise FileNotFoundError(path)
            tmp = path.with_suffix(path.suffix + ".part")
            try:
                with urllib.request.urlopen(url, timeout=120) as response, tmp.open("wb") as out:
                    while block := response.read(1024*1024):
                        out.write(block)
                if sha256(tmp) != expected:
                    raise ValueError(f"{name}: live release differs from pinned vintage; supply archived bytes")
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
            timestamp = datetime.now(timezone.utc).isoformat()
        else:
            # A pre-staged file has no trustworthy download timestamp unless provided in its manifest.
            timestamp = prior.get(name, {}).get("retrieved_at")
        actual = sha256(path)
        if actual != expected:
            raise ValueError(f"{name}: checksum mismatch; expected {expected}, found {actual}")
        manifest[name] = {"url": url, "sha256": actual, "vintage": VINTAGE,
                          "retrieved_at": timestamp, "bytes": path.stat().st_size}
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True)+"\n")
    return manifest

def provenance(manifest, name, source, series_id, basis, **extra):
    item = manifest[name]
    return {"source": source, "series_id": series_id, "vintage": item["vintage"],
            "retrieved_at": item["retrieved_at"], "source_hash": item["sha256"],
            "source_url": item["url"], "basis": basis, "confidence": None, **extra}
