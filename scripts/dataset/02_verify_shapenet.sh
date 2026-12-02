#!/usr/bin/env bash
# Confirm all primary OBJ models in ShapeNetCore v2 category ZIPs exist after extraction.
set -euo pipefail
ZIP_DIR="${SHAPENET_ZIP_DIR:-/mnt/c/Users/Local Admin/datasets/ShapeNetCore}"
RAW_DIR="${SHAPENET_RAW_DIR:-$HOME/research/datasets/shapenetcore_v2/raw}"
REPORT=""
usage() { echo "Usage: $0 [--zip-dir DIRECTORY] [--raw-dir DIRECTORY] [--report FILE]" >&2; }
while (( $# )); do
  case "$1" in
    --zip-dir) ZIP_DIR="${2:?}"; shift 2 ;;
    --raw-dir) RAW_DIR="${2:?}"; shift 2 ;;
    --report) REPORT="${2:?}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) usage; echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done
command -v unzip >/dev/null || { echo 'unzip is required' >&2; exit 1; }
[[ -d "$ZIP_DIR" && -d "$RAW_DIR" ]] || { echo 'Missing ZIP or raw directory' >&2; exit 1; }
shopt -s nullglob
archives=("$ZIP_DIR"/[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].zip)
(( ${#archives[@]} > 0 )) || { echo 'No category ZIPs found' >&2; exit 1; }

# Optional report is overwritten intentionally; output here is diagnostic, not source data.
if [[ -n "$REPORT" ]]; then
  mkdir -p "$(dirname "$REPORT")"
  printf 'synset,zip_obj_count,extracted_obj_count,status\n' > "$REPORT"
fi
mismatches=0; total_expected=0; total_actual=0
for archive in "${archives[@]}"; do
  synset="$(basename "$archive" .zip)"
  # awk returns 0 even if no matching path exists; avoid grep -c / pipefail issues.
  expected=$(unzip -Z -1 "$archive" | awk '/\/models\/model_normalized\.obj$/ {n++} END {print n+0}')
  if [[ -d "$RAW_DIR/$synset" ]]; then
    actual=$(find "$RAW_DIR/$synset" -type f -name model_normalized.obj | wc -l)
  else
    actual=0
  fi
  status=OK
  if (( expected != actual || expected == 0 )); then
    status=MISMATCH
    echo "MISMATCH $synset: ZIP=$expected extracted=$actual" >&2
    mismatches=$((mismatches + 1))
  fi
  if [[ -n "$REPORT" ]]; then
    printf '%s,%s,%s,%s\n' "$synset" "$expected" "$actual" "$status" >> "$REPORT"
  fi
  total_expected=$((total_expected + expected))
  total_actual=$((total_actual + actual))
done
category_dirs=$(find "$RAW_DIR" -mindepth 1 -maxdepth 1 -type d | wc -l)
echo "Archives: ${#archives[@]} | Extracted category directories: $category_dirs"
echo "Primary OBJ entries in ZIPs: $total_expected | Extracted primary OBJ files: $total_actual"
echo "Mismatched categories: $mismatches"
if (( category_dirs != ${#archives[@]} )); then
  echo 'WARNING: number of category directories differs from archive count' >&2
  mismatches=$((mismatches + 1))
fi
(( mismatches == 0 )) || exit 1
# Does not check mesh validity, ZIP contents beyond primary OBJ counts, or file hashes.
