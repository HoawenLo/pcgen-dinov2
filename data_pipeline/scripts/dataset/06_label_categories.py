#!/usr/bin/env python3
"""D04 preparation: add ShapeNet category labels without overwriting original CSVs.

Reads dataset_inventory.csv and category_counts.csv and a ShapeNet synset dictionary.
Writes *_labeled.csv. Does not alter the source datasets or original manifests.
"""
import argparse
import csv
import json
from pathlib import Path


def main():
    root = Path.home() / "research/datasets/manifests"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifests", type=Path, default=root)
    parser.add_argument("--synset-dict", type=Path, default=root / "metadata/shapenet_synset_dict_v2.json")
    parser.add_argument("--force", action="store_true", help="Explicitly replace *_labeled.csv")
    args = parser.parse_args()
    if not args.synset_dict.is_file():
        raise SystemExit(f"Missing mapping: {args.synset_dict}")
    with args.synset_dict.open(encoding="utf-8") as f:
        mapping = json.load(f)
    if not isinstance(mapping, dict):
        raise SystemExit("Expected synset ID -> category name JSON dictionary")

    prepared = []
    missing = set()
    for name in ("dataset_inventory.csv", "category_counts.csv"):
        input_path = args.manifests / name
        output_path = args.manifests / name.replace(".csv", "_labeled.csv")
        if not input_path.is_file():
            raise SystemExit(f"Missing input: {input_path}")
        if output_path.exists() and not args.force:
            raise SystemExit(f"Refusing to overwrite: {output_path}; pass --force if you intend to regenerate")
        with input_path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames or []
            if not {"dataset", "category_id", "category_name"}.issubset(headers):
                raise SystemExit(f"Missing required columns in {input_path}")
            rows = list(reader)
        for row in rows:
            if row["dataset"] == "ShapeNetCore":
                synset = row["category_id"]
                if synset not in mapping:
                    missing.add(synset)
                else:
                    row["category_name"] = mapping[synset]
        prepared.append((output_path, headers, rows))
    if missing:
        raise SystemExit(f"Missing synsets in dictionary; no files written: {sorted(missing)}")
    for path, headers, rows in prepared:
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Saved {path}: {len(rows)} records")
    print("Unmapped ShapeNet synsets: 0")


if __name__ == "__main__":
    main()
