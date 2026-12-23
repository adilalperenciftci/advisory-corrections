import gzip
import hashlib
from pathlib import Path


def content_sha256(path: Path) -> str:
    """Hash the data, not the gzip stream. zlib builds compress the same bytes differently."""
    data = path.read_bytes()
    if path.suffix == ".gz":
        data = gzip.decompress(data)
    return hashlib.sha256(data).hexdigest()
