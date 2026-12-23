#!/usr/bin/env bash
# Bring the Parquet of finished "Integridad PLACSP" runs (.github/workflows/integridad-placsp.yml) into the local archive.
#   just integridad-placsp-pull <run id>...
# Each artifact is unpacked in a new empty folder; only .parquet and *_receipt.json files are kept.
set -euo pipefail
[ $# -gt 0 ] || { echo "usage: $0 <run id>..." >&2; exit 2; }
cd "$(dirname "$0")/.."
dest=etl/data/derived/integridad/placsp
mkdir -p "$dest"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
for run in "$@"; do
  [[ $run =~ ^[0-9]+$ ]] || { echo "not a run id: $run" >&2; exit 2; }
  gh api "repos/{owner}/{repo}/actions/runs/$run/artifacts" --paginate -q '.artifacts[].name' | while read -r name; do
    mkdir -p "$work/$run/$name"
    gh run download "$run" -n "$name" --dir "$work/$run/$name"
    find "$work/$run/$name" -type f \( -name '*.parquet' -o -name '*_receipt.json' \) -exec cp {} "$dest/" \;
    echo "ok $name"
  done
done
echo "$(find "$dest" -name '*_folders.parquet' | wc -l | tr -d ' ') archives in $dest"
