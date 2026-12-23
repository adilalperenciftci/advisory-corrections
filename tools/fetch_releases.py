import argparse
import gzip
import hashlib
import json
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from tools.pin_sources import final_pypi

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 200_000_000


def upload_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def extract_releases(source: dict) -> tuple[list[dict], list[str]]:
    releases, empty = [], []
    for version, files in sorted(source["releases"].items()):
        if not files:
            empty.append(version)
            continue
        times = []
        for item in files:
            value = item.get("upload_time_iso_8601") or item.get("upload_time")
            if not value:
                raise ValueError(f"missing upload time for {version}")
            times.append(upload_time(value))
        earliest = min(times).isoformat().replace("+00:00", "Z")
        releases.append(
            {
                "version": version,
                "first_upload": earliest,
                "yanked": all(bool(item.get("yanked")) for item in files),
            }
        )
    return releases, empty


def fetch_project(name: str, cache: Path) -> tuple[dict | None, dict]:
    raw_file = cache / f"{name}.json"
    meta_file = cache / f"{name}.meta.json"
    if meta_file.is_file():
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        if meta["status"] == "missing":
            return None, meta
        raw = raw_file.read_bytes()
        if hashlib.sha256(raw).hexdigest() != meta["raw_sha256"]:
            raise ValueError(f"cache hash mismatch for {name}")
        return json.loads(raw), meta

    request = urllib.request.Request(
        f"https://pypi.org/pypi/{name}/json",
        headers={"User-Agent": "advisory-corrections/1.0"},
    )
    last_error = None
    for delay in (0.4, 2.0, 8.0, 20.0):
        time.sleep(delay)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError(f"project response exceeds limit: {name}")
            source = json.loads(raw)
            fetched_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            meta = {
                "status": "ok",
                "raw_sha256": hashlib.sha256(raw).hexdigest(),
                "fetched_at": fetched_at,
            }
            tmp = cache / f"{name}.tmp"
            tmp.write_bytes(raw)
            tmp.replace(raw_file)
            meta_file.write_text(
                json.dumps(meta, sort_keys=True) + "\n", encoding="utf-8"
            )
            return source, meta
        except urllib.error.HTTPError as error:
            if error.code in (404, 410):
                meta = {
                    "status": "missing",
                    "http_status": error.code,
                    "raw_sha256": None,
                    "fetched_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                }
                meta_file.write_text(
                    json.dumps(meta, sort_keys=True) + "\n", encoding="utf-8"
                )
                return None, meta
            last_error = error
        except (OSError, TimeoutError) as error:
            last_error = error
    raise RuntimeError(f"could not fetch {name}: {last_error}")


def freeze(snapshot: Path, cache: Path) -> dict:
    cache.mkdir(parents=True, exist_ok=True)
    _, names = final_pypi(snapshot)
    projects, manifest = {}, {}
    for index, name in enumerate(sorted(names), 1):
        source, meta = fetch_project(name, cache)
        releases, empty = extract_releases(source) if source else ([], [])
        projects[name] = releases
        manifest[name] = dict(
            meta, release_count=len(releases), empty_release_keys=empty
        )
        if index % 50 == 0 or index == len(names):
            missing = sum(item["status"] == "missing" for item in manifest.values())
            print(f"project {index}/{len(names)}; missing {missing}", flush=True)

    data = ROOT / "data/release_dates.json.gz"
    with (
        data.open("wb") as packed,
        gzip.GzipFile(filename="", fileobj=packed, mode="wb", mtime=0) as out,
    ):
        out.write(json.dumps(projects, sort_keys=True, separators=(",", ":")).encode())
    result = {
        "sha256": hashlib.sha256(data.read_bytes()).hexdigest(),
        "source_pin": json.loads(
            (ROOT / "data/source_index.json").read_text(encoding="utf-8")
        )["pins"]["github"],
        "project_count": len(names),
        "release_count": sum(len(releases) for releases in projects.values()),
        "known_empty_release_keys": sum(
            len(item["empty_release_keys"]) for item in manifest.values()
        ),
        "missing_projects": sorted(
            name for name, item in manifest.items() if item["status"] == "missing"
        ),
        "projects": manifest,
    }
    path = ROOT / "data/release_dates_manifest.json"
    path.write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    result = freeze(args.snapshot, args.cache)
    print(
        json.dumps(
            {key: value for key, value in result.items() if key != "projects"},
            sort_keys=True,
        )
    )
