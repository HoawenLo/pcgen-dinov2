#!/usr/bin/env bash
# Extract original ModelNet40 OFF meshes into WSL without overwriting existing files.
set -euo pipefail
ZIP_FILE="${MODELNET_ZIP_FILE:-/mnt/c/Users/Local Admin/datasets/ModelNet40.zip}"
RAW_DIR="${MODELNET_RAW_DIR:-$HOME/research/datasets/modelnet40/raw}"
usage() { echo "Usage: $0 [--zip-file FILE] [--raw-dir DIRECTORY]" >&2; }
while (( $# )); do
  case "$1" in
    --zip-file) ZIP_FILE="${2:?}"; shift 2 ;;
    --raw-dir) RAW_DIR="${2:?}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) usage; echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done
command -v unzip >/dev/null || { echo 'unzip is required' >&2; exit 1; }
[[ -f "$ZIP_FILE" ]] || { echo "Missing archive: $ZIP_FILE" >&2; exit 1; }
mkdir -p "$RAW_DIR"
unzip -nq "$ZIP_FILE" -d "$RAW_DIR"
echo "Extracted (without overwriting) into: $RAW_DIR"
echo "Next: run 04_verify_modelnet.sh --raw-dir '$RAW_DIR'"
