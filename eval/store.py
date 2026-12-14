"""Compressed run records: write/read results as .json.gz so every produced file is kept (for rescoring) without bloating the repo."""
import gzip, json
from pathlib import Path


def dump(path, rec):
    path = Path(path)
    path.write_bytes(gzip.compress(json.dumps(rec, separators=(",", ":")).encode(), 9))


def load(path):
    path = Path(path)
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def load_dir(d):
    return [load(f) for f in sorted(Path(d).glob("*.json*"))]


def spent(d):
    return sum(r.get("cost_usd", 0.0) for r in load_dir(d)) if Path(d).exists() else 0.0
