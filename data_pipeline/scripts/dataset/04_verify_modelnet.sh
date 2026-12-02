#!/usr/bin/env bash
# Verify original ModelNet40 OFF train/test splits; useful after extraction.
set -euo pipefail
RAW_DIR="${MODELNET_RAW_DIR:-$HOME/research/datasets/modelnet40/raw}"
EXPECTED_TRAIN=9843; EXPECTED_TEST=2468; EXPECTED_CATEGORIES=40
usage() { echo "Usage: $0 [--raw-dir DIRECTORY] [--expected-train N] [--expected-test N] [--expected-categories N]" >&2; }
while (( $# )); do
  case "$1" in
    --raw-dir) RAW_DIR="${2:?}"; shift 2 ;;
    --expected-train) EXPECTED_TRAIN="${2:?}"; shift 2 ;;
    --expected-test) EXPECTED_TEST="${2:?}"; shift 2 ;;
    --expected-categories) EXPECTED_CATEGORIES="${2:?}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) usage; echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done
root="$RAW_DIR/ModelNet40"
[[ -d "$root" ]] || { echo "Missing extracted ModelNet40 folder: $root" >&2; exit 1; }
train=$(find "$root" -type f -path '*/train/*.off' | wc -l)
test=$(find "$root" -type f -path '*/test/*.off' | wc -l)
total=$(find "$root" -type f -iname '*.off' | wc -l)
categories=$(find "$root" -mindepth 1 -maxdepth 1 -type d | wc -l)
echo "ModelNet40: train=$train test=$test total=$total categories=$categories"
if (( train != EXPECTED_TRAIN || test != EXPECTED_TEST || categories != EXPECTED_CATEGORIES || total != train + test )); then
  echo "MISMATCH: expected train=$EXPECTED_TRAIN test=$EXPECTED_TEST categories=$EXPECTED_CATEGORIES" >&2
  exit 1
fi
echo 'ModelNet40 primary OFF counts and splits verified.'
# Does not verify mesh validity or duplicate geometries.
