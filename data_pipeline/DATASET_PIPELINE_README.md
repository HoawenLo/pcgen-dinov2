# Dataset preparation pipeline — MSc/BMVC research

This package saves the repeatable commands for **D02 extraction**, **D03 inventory**, and **D04 category-name/overlap mapping** as scripts. It uses only Bash, `unzip`, and Python's standard library. It is intended for **WSL2 Ubuntu**. No PyTorch or CUDA is needed for these steps.

## Current recorded state (from your terminal outputs, 11 November 2026)

- ShapeNetCore v2: **55 ZIPs**, **55 extracted synset folders**, **52,472 primary `model_normalized.obj` files**; each archive's primary OBJ count matched its extracted count.
- ModelNet40: **40 categories**, **12,311 OFF files** = **9,843 train + 2,468 test**.
- D03 inventory: **64,783 records** across the two datasets, with **0 reported inventory issues**.
- Synset dictionary: **55** mappings, including `02691156 = airplane`, `03001627 = chair`, `02843684 = birdhouse`.
- Labelled inventory: 52,472 ShapeNet records and **0 missing category names**.
- **Next task: D04** — generate the *draft* category mapping, then manually review non-exact names and duplicate/near-duplicate risks.

These are *inventory/count checks*. They do **not** establish that every original mesh has valid geometry, is watertight, or is unique. Those are later screening tasks.

## Install this script collection

Download `research_dataset_scripts.zip`, then from **WSL** run (replace `YOUR_WINDOWS_USERNAME` with your actual Windows user folder, including any spaces):

```bash
mkdir -p ~/research
unzip -n "/mnt/c/Users/YOUR_WINDOWS_USERNAME/Downloads/research_dataset_scripts.zip" -d ~/research
chmod +x ~/research/scripts/dataset/*.sh
```

If you saved the ZIP at a different location, adjust the input path. The ZIP has `scripts/dataset/` at its root, so the scripts will land in `~/research/scripts/dataset/`. It does **not** overwrite your previously downloaded `~/research/scripts/prepare_dataset_inventory.py`.

List scripts:

```bash
ls ~/research/scripts/dataset
```

## What to run **now**

You already have the extracted datasets and labelled manifests, so **do not rerun steps 01–06 just to reproduce them**. Run D04:

```bash
python3 ~/research/scripts/dataset/07_create_category_mapping.py
```

Expected output:

```text
~/research/datasets/manifests/category_mapping_draft.csv
```

The script makes preliminary exact-name candidates and includes **unmatched categories from both datasets**. Review them manually for synonyms, differing taxonomy scopes, broader/narrower categories, and other ambiguities. Do **not** treat an exact category-name match as proof that underlying meshes are independent. D09–D10 handle duplicate/near-duplicate screening.

To preview:

```bash
head -n 12 ~/research/datasets/manifests/category_mapping_draft.csv
```

If the draft already exists, the script refuses to overwrite it. Pass a new path with `--out`, or use `--force` only after saving your edits.

## Reference commands for D02–D04 (only if reproducing on a new machine)

### 01 — Extract ShapeNetCore v2 ZIPs

```bash
bash ~/research/scripts/dataset/01_extract_shapenet.sh \
  --zip-dir "/mnt/c/Users/Local Admin/datasets/ShapeNetCore" \
  --raw-dir "$HOME/research/datasets/shapenetcore_v2/raw"
```

The ZIPs contain the `synset_id/` folder already. `unzip -n` does not overwrite existing extracted files.

### 02 — Verify ShapeNet primary OBJ file counts

```bash
bash ~/research/scripts/dataset/02_verify_shapenet.sh \
  --zip-dir "/mnt/c/Users/Local Admin/datasets/ShapeNetCore" \
  --raw-dir "$HOME/research/datasets/shapenetcore_v2/raw" \
  --report "$HOME/research/datasets/manifests/shapenet_extraction_counts.csv"
```

Checks each archive's `model_normalized.obj` count against the corresponding extracted category folder. This does not hash every extracted file or test whether OBJ meshes parse successfully.

### 03 — Extract ModelNet40 (original OFF dataset)

```bash
bash ~/research/scripts/dataset/03_extract_modelnet.sh \
  --zip-file "/mnt/c/Users/Local Admin/datasets/ModelNet40.zip" \
  --raw-dir "$HOME/research/datasets/modelnet40/raw"
```

### 04 — Verify ModelNet40 counts and original splits

```bash
bash ~/research/scripts/dataset/04_verify_modelnet.sh
```

Uses expected 9,843 train, 2,468 test, 40 categories.

### 05 — Recreate D03 inventory without touching existing records

```bash
python3 ~/research/scripts/dataset/05_create_inventory.py \
  --out "$HOME/research/datasets/manifests/rebuild_test"
```

Reads your existing `~/research/datasets/manifests/metadata/shapenet_synset_dict_v2.json` for names. To deliberately replace `dataset_inventory.csv`, `category_counts.csv`, and `inventory_report.txt` at the original location, pass `--force`; do not do this until you have checked/archived the existing outputs.

### 06 — Apply the synset dictionary to older inventories

```bash
python3 ~/research/scripts/dataset/06_label_categories.py
```

Creates `dataset_inventory_labeled.csv` and `category_counts_labeled.csv`. Since these **already exist** on your machine, the script will refuse to overwrite them. Regeneration requires `--force`; your existing labelled files are fine and require no further action.

### 07 — Create D04 draft overlap mapping

```bash
python3 ~/research/scripts/dataset/07_create_category_mapping.py
```

## Basic verification and reproducibility

Record which datasets and archives were used. For example, run this once to produce a checksums file for all ShapeNet ZIPs and ModelNet40:

```bash
cd "/mnt/c/Users/Local Admin/datasets"
sha256sum ShapeNetCore/[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].zip ModelNet40.zip \
  > "$HOME/research/datasets/manifests/source_archive_sha256.txt"
```

This hashes compressed source archives only, so you can verify future copies. Keep raw dataset files and large processed data outside Git; use the supplied `.gitignore.sample` as a starting point if you create a repo.

## Scope and next tasks

- **D02 — Complete:** extraction and count checks.
- **D03 — Complete:** model inventory and category counts, with category labels enriched.
- **D04 — In progress:** draft matching plus manual verification.
- **D05 onward — Not yet implemented:** actual mesh parsing/validity, degenerate triangles, watertightness, near-duplicate geometry, point sampling, rendering, train/test leakage and evaluation splits.

All reported object counts are from your terminal outputs, not from running these scripts against your personal dataset here. There is no dataset data bundled in this ZIP.
