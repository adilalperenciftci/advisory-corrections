import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify(root: Path, pdf_dir: Path) -> list[dict]:
    records = json.loads((root / "data/literature.json").read_text(encoding="utf-8"))
    for item in records:
        pdf = pdf_dir / f"{item['arxiv_id']}.pdf"
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != item["pdf_sha256"]:
            raise ValueError(f"literature PDF hash mismatch: {pdf}")
        if item["url"] != f"https://arxiv.org/abs/{item['arxiv_id']}":
            raise ValueError(f"literature URL mismatch: {item['arxiv_id']}")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--pdf-dir", type=Path, required=True)
    args = parser.parse_args()
    for record in verify(args.root, args.pdf_dir):
        print(
            json.dumps(
                {
                    "arxiv_id": record["arxiv_id"],
                    "title": record["title"],
                    "pdf_sha256": record["pdf_sha256"],
                    "sections_read": record["sections_read"],
                    "measured": record["measured"],
                    "comparison": record["comparison"],
                },
                sort_keys=True,
            )
        )
