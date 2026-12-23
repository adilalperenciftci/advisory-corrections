import argparse
import os
from pathlib import Path

from manual_compare import compare


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manual", type=Path)
    args = parser.parse_args()
    if args.manual is None:
        parser.error("use --manual with a saved answer file")
    root = Path(__file__).resolve().parent
    out = Path(os.environ.get("ADVISORY_OUT", root.parent / "out"))
    print(compare(root, args.manual, out))


if __name__ == "__main__":
    main()
