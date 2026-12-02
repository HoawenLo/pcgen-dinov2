#!/usr/bin/env bash
# Extract ShapeNetCore v2 category ZIPs safely into Linux filesystem.
set -euo pipefail

ZIP_DIR="${SHAPENET_ZIP_DIR:-/mnt/c/Users/Local Admin/datasets/ShapeNetCore}"
RAW_DIR="${SHAPENET_RAW_DIR:-$HOME/research/datasets/shapenetcore_v2/raw}"

usage() {
  echo "Usage: $0 [--zip-dir DIRECTORY] [--raw-dir DIRECTORY]" >&2
}
while (( $# )); do
  case "$1" in
    --zip-dir) ZIP_DIR="${2:?Missing --zip-dir value}"; shift 2 ;;
    --raw-dir) RAW_DIR="${2:?Missing --raw-dir value}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) usage; echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

command -v unzip >/dev/null || { echo 'Install unzip: sudo apt install unzip' >&2; exit 1; }
[[ -d "$ZIP_DIR" ]] || { echo "ZIP directory not found: $ZIP_DIR" >&2; exit 1; }
mkdir -p "$RAW_DIR"
shopt -s nullglob
archives=("$ZIP_DIR"/[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].zip)
(( ${#archives[@]} > 0 )) || { echo "No eight-digit ZIP archives in $ZIP_DIR" >&2; exit 1; }

failed=0
for archive in "${archives[@]}"; do
  synset="$(basename "$archive" .zip)"
  # ShapeNetCore v2 per-synset ZIPs contain the synset directory at their root.
  echo "Extracting $synset ..."
  if ! unzip -nq "$archive" -d "$RAW_DIR"; then
    echo "ERROR: extracting $archive" >&2
    failed=$((failed + 1))
  fi
done
echo "Processed ${#archives[@]} category archives. Extraction errors: $failed"
echo "Next: run 02_verify_shapenet.sh --zip-dir '$ZIP_DIR' --raw-dir '$RAW_DIR'"
(( failed == 0 )) || exit 1
# Important: -n skips already-existing files. The verification script checks OBJ counts.
