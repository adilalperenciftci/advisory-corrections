import hashlib
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = """import os

if os.environ.get("ADVISORY_ARCHIVE_GUARD") == "1":
    from archive_guard import install

    install()
"""


def install():
    destination = Path(sysconfig.get_path("purelib"))
    source = ROOT / "archive_guard.py"
    guard = destination / "archive_guard.py"
    site = destination / "sitecustomize.py"
    if site.exists() and site.read_text(encoding="utf-8") != SITE:
        raise ValueError(f"sitecustomize already exists: {site}")
    guard.write_bytes(source.read_bytes())
    site.write_text(SITE, encoding="utf-8")
    print(hashlib.sha256(guard.read_bytes()).hexdigest())


if __name__ == "__main__":
    install()
