#!/usr/bin/env python3
"""D04: Create a bidirectional *draft* ShapeNetCore–ModelNet40 category map.

Exact name matches are provisional candidates only. Non-matches require manual
review; this script does not assume that shared labels imply identical objects
or that similar labels mean the same taxonomy.
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

FIELDS = [
    "shapenet_synset", "shapenet_category", "shapenet_count",
    "modelnet_category", "modelnet_count", "relationship", "review_notes",
]


def normalise(name):
    return " ".join(name.casefold().replace("_", " ").replace("-", " ").split())


def main():
    root = Path.home() / "research/datasets/manifests"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--counts", type=Path, default=root / "category_counts_labeled.csv")
    parser.add_argument("--out", type=Path, default=root / "category_mapping_draft.csv")
    parser.add_argument("--force", action="store_true", help="Explicitly replace an existing draft mapping")
    args = parser.parse_args()
    if not args.counts.is_file():
        raise SystemExit(f"Missing labelled counts: {args.counts}")
    if args.out.exists() and not args.force:
        raise SystemExit(f"Refusing to overwrite existing mapping: {args.out}. Pass --force or use a new --out filename.")

    shapenet = []
    modelnet = []
    with args.counts.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["dataset"] == "ShapeNetCore":
                shapenet.append(row)
            elif row["dataset"] == "ModelNet40":
                modelnet.append(row)
    if not shapenet or not modelnet:
        raise SystemExit("Expected categories from both ShapeNetCore and ModelNet40")

    mn_by_name = defaultdict(list)
    for r in modelnet:
        mn_by_name[normalise(r["category_name"])].append(r)

    output_rows = []
    used_mn = set()
    for sn in sorted(shapenet, key=lambda r: (r["category_name"], r["category_id"])):
        matches = mn_by_name.get(normalise(sn["category_name"]), [])
        if len(matches) == 1:
            mn = matches[0]
            used_mn.add(mn["category_id"])
            output_rows.append({
                "shapenet_synset": sn["category_id"], "shapenet_category": sn["category_name"],
                "shapenet_count": sn["total"], "modelnet_category": mn["category_name"],
                "modelnet_count": mn["total"], "relationship": "exact_name_candidate",
                "review_notes": "Verify semantic scope; check object duplicates separately",
            })
        else:
            output_rows.append({
                "shapenet_synset": sn["category_id"], "shapenet_category": sn["category_name"],
                "shapenet_count": sn["total"], "modelnet_category": "", "modelnet_count": "",
                "relationship": "manual_review_shapenet", "review_notes": "Check synonyms/broader/narrower categories",
            })

    for mn in sorted(modelnet, key=lambda r: r["category_name"]):
        if mn["category_id"] in used_mn:
            continue
        output_rows.append({
            "shapenet_synset": "", "shapenet_category": "", "shapenet_count": "",
            "modelnet_category": mn["category_name"], "modelnet_count": mn["total"],
            "relationship": "manual_review_modelnet", "review_notes": "No exact-name match; review ShapeNet synonyms",
        })

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(output_rows)
    exact = sum(r["relationship"] == "exact_name_candidate" for r in output_rows)
    print(f"ShapeNet categories: {len(shapenet)}")
    print(f"ModelNet categories: {len(modelnet)}")
    print(f"Exact-name candidate pairs: {exact}")
    print(f"ShapeNet entries needing review: {len(shapenet) - exact}")
    print(f"ModelNet categories needing review: {len(modelnet) - exact}")
    print(f"Saved draft mapping: {args.out}")
    print("D04 is NOT complete until ambiguous names are reviewed manually.")


if __name__ == "__main__":
    main()
