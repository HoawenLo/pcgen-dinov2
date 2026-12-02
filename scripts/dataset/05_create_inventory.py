#!/usr/bin/env python3
"""D03: Scan extracted ShapeNetCore v2 OBJ and original ModelNet40 OFF models.

Creates dataset_inventory.csv, category_counts.csv, inventory_report.txt.
Does not edit raw datasets. Refuses to overwrite existing inventory files without
an explicit --force flag; --out can point to a separate rehearsal directory.
Uses Python standard library only.
"""
import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

UID_FORMAT = re.compile(r"^\d{8}$")
INVENTORY_FIELDS = [
    "dataset", "dataset_version", "object_uid", "model_id", "category_id",
    "category_name", "file_path", "file_format", "original_split", "inventory_status",
]
COUNT_FIELDS = ["dataset", "category_id", "category_name", "total", "train", "test", "unassigned"]


def load_synset_map(path):
    if path is None:
        return {}
    if not path.is_file():
        raise SystemExit(f"Synset mapping not found: {path}")
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        return {str(k): str(v) for k, v in data.items()}
    if isinstance(data, list):
        return {str(x["synsetId"]): str(x.get("name", "")) for x in data if isinstance(x, dict) and "synsetId" in x}
    raise SystemExit("Expected synset mapping as dictionary or taxonomy list")


def scan(shapenet_raw, modelnet_raw, mapping):
    rows, issues = [], []
    if not shapenet_raw.is_dir():
        raise SystemExit(f"ShapeNet raw directory not found: {shapenet_raw}")
    if not modelnet_raw.is_dir():
        raise SystemExit(f"ModelNet raw directory not found: {modelnet_raw}")

    for mesh in sorted(shapenet_raw.rglob("model_normalized.obj")):
        if not mesh.is_file():
            continue
        model_id = mesh.parent.parent.name
        synset = mesh.parent.parent.parent.name
        if not UID_FORMAT.fullmatch(synset) or mesh.parent.name != "models":
            issues.append(f"Unexpected ShapeNet path: {mesh}")
            continue
        rows.append({
            "dataset": "ShapeNetCore", "dataset_version": "v2",
            "object_uid": f"shapenetcore_v2:{synset}:{model_id}",
            "model_id": model_id, "category_id": synset,
            "category_name": mapping.get(synset, ""),
            "file_path": str(mesh.resolve()), "file_format": ".obj",
            "original_split": "unassigned", "inventory_status": "found",
        })

    for mesh in sorted(modelnet_raw.rglob("*.off")):
        if not mesh.is_file():
            continue
        split = mesh.parent.name.lower()
        category = mesh.parent.parent.name
        if split not in ("train", "test"):
            issues.append(f"Unexpected ModelNet path: {mesh}")
            continue
        rows.append({
            "dataset": "ModelNet40", "dataset_version": "original OFF",
            "object_uid": f"modelnet40:{category}:{mesh.stem}",
            "model_id": mesh.stem, "category_id": category, "category_name": category,
            "file_path": str(mesh.resolve()), "file_format": ".off",
            "original_split": split, "inventory_status": "found",
        })

    uids = [r["object_uid"] for r in rows]
    duplicates = [uid for uid, n in Counter(uids).items() if n > 1]
    issues.extend(f"Duplicate UID: {uid}" for uid in duplicates)
    return rows, issues


def save(rows, issues, out):
    out.mkdir(parents=True, exist_ok=True)
    with (out / "dataset_inventory.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=INVENTORY_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    groups = defaultdict(Counter)
    for r in rows:
        groups[(r["dataset"], r["category_id"], r["category_name"])][r["original_split"]] += 1
    with (out / "category_counts.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COUNT_FIELDS)
        for key, counts in sorted(groups.items()):
            writer.writerow([*key, sum(counts.values()), counts["train"], counts["test"], counts["unassigned"]])

    totals = Counter(r["dataset"] for r in rows)
    report = [
        f"Total inventory rows: {len(rows)}",
        *[f"{dataset}: {n} models" for dataset, n in sorted(totals.items())],
        f"Categories: {len(groups)}",
        f"Inventory issues: {len(issues)}",
        *issues,
    ]
    (out / "inventory_report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report[:5]))
    print(f"Saved to: {out}")


def main():
    root = Path.home() / "research/datasets"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shapenet-raw", type=Path, default=root / "shapenetcore_v2/raw")
    parser.add_argument("--modelnet-raw", type=Path, default=root / "modelnet40/raw")
    parser.add_argument("--out", type=Path, default=root / "manifests")
    parser.add_argument("--synset-dict", type=Path, default=root / "manifests/metadata/shapenet_synset_dict_v2.json")
    parser.add_argument("--force", action="store_true", help="Explicitly replace existing inventory outputs")
    args = parser.parse_args()
    outputs = [args.out / name for name in ("dataset_inventory.csv", "category_counts.csv", "inventory_report.txt")]
    existing = [p for p in outputs if p.exists()]
    if existing and not args.force:
        raise SystemExit("Refusing to overwrite existing outputs. Use --out NEW_DIRECTORY for a rerun or --force intentionally.\n" + "\n".join(map(str, existing)))
    mapping = load_synset_map(args.synset_dict)
    rows, issues = scan(args.shapenet_raw, args.modelnet_raw, mapping)
    if not rows:
        raise SystemExit("No primary 3D models found; refusing to write empty inventory")
    save(rows, issues, args.out)
    if issues:
        raise SystemExit("Inventory created with issues; review inventory_report.txt")


if __name__ == "__main__":
    main()
