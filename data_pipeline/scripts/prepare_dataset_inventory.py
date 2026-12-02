#!/usr/bin/env python3
"""Extract ShapeNetCore v2 category ZIPs and build a D03 dataset inventory.

No third-party Python packages required.

Example:
    python prepare_dataset_inventory.py \
      --shapenet-zips "datasets/shapenetcore_v2/downloads" \
      --shapenet-raw "datasets/shapenetcore_v2/raw" \
      --modelnet-raw "datasets/modelnet40/raw" \
      --out "datasets/manifests" \
      --extract-shapenet

To inventory already-extracted files, omit --extract-shapenet.
If ModelNet40 isn't downloaded yet, leave its folder empty; rerun later.
"""

import argparse
import csv
import json
import re
import stat
import zipfile
from collections import defaultdict
from pathlib import Path

SYNSET_PATTERN = re.compile(r"^\d{8}$")


def extract_categories(download_dir: Path, raw_dir: Path) -> None:
    zips = sorted(p for p in download_dir.glob("*.zip") if SYNSET_PATTERN.fullmatch(p.stem))
    if not zips:
        print(f"No eight-digit category ZIPs found in {download_dir}")
        return
    for archive in zips:
        synset = archive.stem
        extracted = skipped = 0
        try:
            with zipfile.ZipFile(archive) as zf:
                # Determine wrapper folders from a canonical v2 OBJ path.
                example = next((n for n in zf.namelist()
                                if n.replace('\\', '/').endswith('/models/model_normalized.obj')), None)
                strip_prefix = []
                if example:
                    example_parts = list(Path(example.replace('\\', '/')).parts)
                    if synset in example_parts:
                        strip_prefix = example_parts[:example_parts.index(synset) + 1]
                    elif 'models' in example_parts:
                        model_idx = example_parts.index('models') - 1
                        strip_prefix = example_parts[:model_idx]
                for entry in zf.infolist():
                    if entry.is_dir():
                        continue
                    # Skip macOS metadata and symbolic links.
                    parts = list(Path(entry.filename.replace('\\', '/')).parts)
                    if not parts or any(p in ("..", "") for p in parts) or parts[0].startswith("__MACOSX"):
                        skipped += 1
                        continue
                    if stat.S_ISLNK(entry.external_attr >> 16):
                        skipped += 1
                        continue
                    # Preserve the model directory while removing archive wrapper folders.
                    if strip_prefix and parts[:len(strip_prefix)] == strip_prefix:
                        parts = parts[len(strip_prefix):]
                    if not parts:
                        continue
                    dest = raw_dir / synset / Path(*parts)
                    if dest.exists():
                        skipped += 1
                        continue
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(entry) as source, dest.open('wb') as target:
                        # Copy in bounded chunks, avoiding memory spikes.
                        while True:
                            chunk = source.read(1024 * 1024)
                            if not chunk:
                                break
                            target.write(chunk)
                    extracted += 1
            print(f"{archive.name}: extracted {extracted} files, skipped {skipped}")
        except (OSError, zipfile.BadZipFile) as exc:
            print(f"WARNING: failed to extract {archive}: {exc}")


def load_taxonomy(download_dir: Path, raw_dir: Path):
    paths = [download_dir / 'taxonomy.json', raw_dir / 'taxonomy.json',
             download_dir.parent / 'taxonomy.json', raw_dir.parent / 'taxonomy.json']
    for path in paths:
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
                if isinstance(data, list):
                    mapping = {str(x.get('synsetId')): str(x.get('name', ''))
                               for x in data if isinstance(x, dict) and x.get('synsetId')}
                    print(f"Loaded taxonomy for {len(mapping)} synsets: {path}")
                    return mapping
            except (ValueError, OSError) as exc:
                print(f"WARNING: cannot read taxonomy {path}: {exc}")
    print("Note: taxonomy.json not found. ShapeNet category names will be blank (IDs retained).")
    return {}


def build_inventory(shape_raw: Path, model_raw: Path, taxonomy: dict):
    records = []
    issues = []
    shapenet_paths = [p for p in shape_raw.rglob('*') if p.is_file() and p.name == 'model_normalized.obj'] if shape_raw.exists() else []
    for mesh in sorted(shapenet_paths):
        # Standard v2 layout: <root>/<synset>/<model ID>/models/model_normalized.obj
        model_dir = mesh.parent.parent
        model_id = model_dir.name
        synset_id = model_dir.parent.name
        if not SYNSET_PATTERN.fullmatch(synset_id):
            issues.append(f"Unexpected ShapeNet mesh path: {mesh}")
            continue
        records.append({
            'dataset': 'ShapeNetCore', 'dataset_version': 'v2',
            'object_uid': f'shapenetcore_v2:{synset_id}:{model_id}',
            'model_id': model_id, 'category_id': synset_id,
            'category_name': taxonomy.get(synset_id, ''),
            'file_path': str(mesh.resolve()), 'file_format': '.obj',
            'original_split': 'unassigned', 'inventory_status': 'found'
        })

    modelnet_paths = [p for p in model_raw.rglob('*') if p.is_file() and p.suffix.lower() == '.off'] if model_raw.exists() else []
    for mesh in sorted(modelnet_paths):
        # Standard layout: <root>/ModelNet40/<category>/<train|test>/<name>.off
        split = mesh.parent.name.lower()
        category = mesh.parent.parent.name
        if split not in ('train', 'test'):
            issues.append(f"Unexpected ModelNet40 mesh path: {mesh}")
            continue
        records.append({
            'dataset': 'ModelNet40', 'dataset_version': 'original OFF',
            'object_uid': f'modelnet40:{category}:{mesh.stem}',
            'model_id': mesh.stem, 'category_id': category,
            'category_name': category,
            'file_path': str(mesh.resolve()), 'file_format': '.off',
            'original_split': split, 'inventory_status': 'found'
        })

    seen = set()
    for row in records:
        if row['object_uid'] in seen:
            issues.append(f"Repeated object UID: {row['object_uid']}")
        seen.add(row['object_uid'])
    return records, issues


def write_outputs(records, issues, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    columns = ['dataset', 'dataset_version', 'object_uid', 'model_id',
               'category_id', 'category_name', 'file_path', 'file_format',
               'original_split', 'inventory_status']
    inventory_path = out / 'dataset_inventory.csv'
    with inventory_path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(records)

    groups = defaultdict(lambda: {'train': 0, 'test': 0, 'unassigned': 0})
    for r in records:
        key = (r['dataset'], r['category_id'], r['category_name'])
        groups[key][r['original_split']] += 1
    counts_path = out / 'category_counts.csv'
    with counts_path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['dataset', 'category_id', 'category_name', 'total', 'train', 'test', 'unassigned'])
        for key, splits in sorted(groups.items()):
            writer.writerow([*key, sum(splits.values()), splits['train'], splits['test'], splits['unassigned']])

    totals = defaultdict(int)
    for r in records:
        totals[r['dataset']] += 1
    report = [f"Total inventory rows: {len(records)}", *[f"{k}: {v} models" for k,v in sorted(totals.items())],
              f"Categories: {len(groups)}", f"Inventory issues: {len(issues)}", *issues]
    report_path = out / 'inventory_report.txt'
    report_path.write_text('\n'.join(report) + '\n', encoding='utf-8')
    print('\n'.join(report[:4]))
    print(f"Saved: {inventory_path}\nSaved: {counts_path}\nSaved: {report_path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--shapenet-zips', type=Path, required=True)
    parser.add_argument('--shapenet-raw', type=Path, required=True)
    parser.add_argument('--modelnet-raw', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--extract-shapenet', action='store_true',
                        help='Extract each ShapeNet category ZIP first. Existing files are not overwritten.')
    args = parser.parse_args()
    if args.extract_shapenet:
        extract_categories(args.shapenet_zips, args.shapenet_raw)
    taxonomy = load_taxonomy(args.shapenet_zips, args.shapenet_raw)
    rows, issues = build_inventory(args.shapenet_raw, args.modelnet_raw, taxonomy)
    write_outputs(rows, issues, args.out)

if __name__ == '__main__':
    main()
