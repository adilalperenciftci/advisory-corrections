import gzip
import hashlib
import json
from pathlib import Path


def content_sha256(path: Path) -> str:
    """Hash the data, not the gzip stream. zlib builds compress the same bytes differently."""
    data = path.read_bytes()
    if path.suffix == ".gz":
        data = gzip.decompress(data)
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, value) -> None:
    """Write the same bytes on every system. Windows would end the lines with CRLF."""
    text = json.dumps(value, sort_keys=True, indent=2) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
