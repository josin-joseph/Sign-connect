"""Assign signer-disjoint train, validation, and test groups in a CSV manifest."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from .dataset import write_split_manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Input CSV without a split column")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.manifest.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    write_split_manifest(rows, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
