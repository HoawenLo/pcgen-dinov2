#!/usr/bin/env python3
"""Read-only audit of the ShapeNetCore v2 / ModelNet40 dataset manifests.

Usage:
    python3 10_audit_dataset.py
    python3 10_audit_dataset.py --manifests ~/research/datasets/manifests

Does not modify datasets or manifests. Does not parse or validate mesh geometry.
"""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

EXPECTED = {
    "ShapeNetCore": {"total": 52472, "categories": 55, "splits": {"unassigned": 52472}, "extension": ".obj"},
    "ModelNet40": {"total": 12311, "categories": 40, "splits": {"train": 9843, "test": 2468}, "extension": ".off"},
}


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifests", type=Path,
                        default=Path.home() / "research/datasets/manifests")
    args = parser.parse_args()
    root = args.manifests.expanduser().resolve()
    errors, warnings = [], []

    def check(condition, message):
        print(f"{'PASS' if condition else 'FAIL'}  {message}")
        if not condition:
            errors.append(message)

    def warn(message):
        print(f"WARN  {message}")
        warnings.append(message)

    labeled = root / "dataset_inventory_labeled.csv"
    counts_csv = root / "category_counts_labeled.csv"
    if not labeled.is_file() or not counts_csv.is_file():
        print("FAIL  Missing dataset_inventory_labeled.csv or category_counts_labeled.csv")
        return 1

    print(f"Auditing {root}\n")
    totals = Counter()
    splits = Counter()
    categories = {d: set() for d in EXPECTED}
    category_counts = Counter()
    category_splits = Counter()
    uid_seen = set()
    path_seen = set()
    missing_meshes = []
    duplicate_ids = []
    duplicate_paths = []
    missing_names = []
    malformed = []
    shapenet_names = {}
    n = 0

    for row in read_csv(labeled):
        n += 1
        dataset = row.get("dataset", "")
        category = row.get("category_id", "")
        name = row.get("category_name", "")
        uid = row.get("object_uid", "")
        split = row.get("original_split", "")
        path = row.get("file_path", "")

        if dataset not in EXPECTED or not category or not uid or not path:
            if len(malformed) < 5:
                malformed.append((n, dataset, category, uid, path))
            continue
        totals[dataset] += 1
        splits[(dataset, split)] += 1
        categories[dataset].add(category)
        category_counts[(dataset, category)] += 1
        category_splits[(dataset, category, split)] += 1
        if not name and len(missing_names) < 5:
            missing_names.append((n, dataset, category))
        if uid in uid_seen and len(duplicate_ids) < 5:
            duplicate_ids.append(uid)
        uid_seen.add(uid)
        if path in path_seen and len(duplicate_paths) < 5:
            duplicate_paths.append(path)
        path_seen.add(path)
        p = Path(path)
        if not p.is_file() and len(missing_meshes) < 5:
            missing_meshes.append(str(p))
        if p.suffix.lower() != EXPECTED[dataset]["extension"]:
            if len(malformed) < 5:
                malformed.append((n, "unexpected extension", str(p)))
        if dataset == "ShapeNetCore":
            old = shapenet_names.setdefault(category, name)
            if old != name and len(malformed) < 5:
                malformed.append((n, "inconsistent ShapeNet name", category, old, name))

    check(n == 64783, f"Inventory has {n:,} rows (expected 64,783)")
    for dataset, expectation in EXPECTED.items():
        check(totals[dataset] == expectation["total"],
              f"{dataset}: {totals[dataset]:,} models (expected {expectation['total']:,})")
        check(len(categories[dataset]) == expectation["categories"],
              f"{dataset}: {len(categories[dataset])} categories (expected {expectation['categories']})")
        actual_splits = {split: cnt for (d, split), cnt in splits.items() if d == dataset}
        check(actual_splits == expectation["splits"],
              f"{dataset} split counts: {actual_splits}")

    check(not malformed, f"No malformed inventory rows (examples: {malformed})")
    check(not missing_names, f"No missing category names (examples: {missing_names})")
    check(not duplicate_ids, f"No duplicate object UIDs (examples: {duplicate_ids})")
    check(not duplicate_paths, f"No duplicate inventory file paths (examples: {duplicate_paths})")
    check(not missing_meshes, f"All {len(path_seen):,} referenced mesh paths exist (missing examples: {missing_meshes})")

    summary_rows = list(read_csv(counts_csv))
    check(len(summary_rows) == 95, f"Category summary has {len(summary_rows)} rows (expected 95)")
    covered = set()
    mismatches = []
    for row in summary_rows:
        key = (row["dataset"], row["category_id"])
        if key in covered:
            mismatches.append((key, "duplicate category summary row"))
        covered.add(key)
        expected_row = {
            "total": category_counts[key],
            "train": category_splits[(*key, "train")],
            "test": category_splits[(*key, "test")],
            "unassigned": category_splits[(*key, "unassigned")],
        }
        try:
            observed = {k: int(row[k]) for k in expected_row}
        except (ValueError, KeyError):
            observed = {"invalid": row}
        if observed != expected_row:
            mismatches.append((key, observed, expected_row))
    check(covered == set(category_counts) and not mismatches,
          f"Category summary agrees with inventory (mismatch examples: {mismatches[:3]})")

    taxonomy = root / "metadata/shapenet_synset_dict_v2.json"
    if taxonomy.is_file():
        try:
            with taxonomy.open(encoding="utf-8") as f:
                mapping = json.load(f)
            check(len(mapping) == 55 and set(mapping) == categories["ShapeNetCore"] and
                  all(mapping[k] == v for k, v in shapenet_names.items()),
                  f"Taxonomy has {len(mapping)} correct ShapeNet synset/name pairs")
        except (json.JSONDecodeError, OSError) as e:
            check(False, f"Taxonomy file readable as JSON: {e}")
    else:
        warn("Metadata taxonomy JSON is missing")

    mapping_file = root / "category_mapping_draft.csv"
    if mapping_file.is_file():
        relationships = Counter(r.get("relationship", "") for r in read_csv(mapping_file))
        count = sum(relationships.values())
        check(count == 79 and relationships.get("exact_name_candidate") == 16 and
              relationships.get("manual_review_shapenet") == 39 and
              relationships.get("manual_review_modelnet") == 24,
              f"D04 draft mapping: {count} rows; status counts: {dict(relationships)}")
        warn("D04 mappings are candidates only; semantic review is not yet complete")
    else:
        warn("D04 category_mapping_draft.csv is missing")

    hashes = root / "source_archive_sha256.txt"
    if hashes.is_file():
        lines = [line for line in hashes.read_text(encoding="utf-8").splitlines() if line.strip()]
        pattern = re.compile(r"^[0-9a-fA-F]{64} [ *].+\.zip$")
        if len(lines) != 56 or not all(pattern.match(line) for line in lines):
            warn(f"Checksum manifest has {len(lines)} populated lines; expected 56 valid SHA-256 entries")
        else:
            print("PASS  56 SHA-256 entries recorded (hashes NOT recomputed by this audit)")
    else:
        warn("source_archive_sha256.txt missing")

    report = root / "inventory_report.txt"
    if report.is_file():
        text = report.read_text(encoding="utf-8")
        if "Inventory issues: 0" not in text:
            warn("inventory_report.txt does not report zero inventory issues")
        else:
            print("PASS  Original inventory report records zero inventory issues")
    else:
        warn("Original inventory_report.txt missing")

    print(f"\nRESULT: {len(errors)} failure(s), {len(warnings)} warning(s)")
    if errors:
        print("The dataset manifests need attention before experiments.")
        return 1
    print("Manifest checks passed. This does NOT verify mesh geometry, duplicate 3D objects, or SHA-256 contents.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
