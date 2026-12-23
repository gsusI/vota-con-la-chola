#!/usr/bin/env python3
"""Publish the open tables of /datos/ to the Hugging Face dataset, without exporting the database again.

    just etl-publish-hf-tables-dry-run     # build the Parquet files and the card in a folder
    just etl-publish-hf-tables             # and upload them

The rest of the dataset (database snapshots) stays as it is; scripts/publicar_hf_snapshot.py writes the same tables and card
when it publishes a new snapshot.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from publicdata_publish import open_tables  # noqa: E402
from publicdata_publish.hf_snapshot import load_dotenv, resolve_setting, sha256_file  # noqa: E402


def published_card(repo: str) -> str:
    with urllib.request.urlopen(f"https://huggingface.co/datasets/{repo}/raw/main/README.md", timeout=60) as r:
        return r.read().decode("utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env-file", type=Path, default=ROOT / ".env")
    ap.add_argument("--out", type=Path, help="keep the bundle in this folder (a temporary one by default)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    env = load_dotenv(a.env_file)
    repo = resolve_setting("HF_DATASET_REPO_ID", "", env) or "vota-con-la-chola-data"
    if "/" not in repo:
        repo = f"{resolve_setting('HF_USERNAME', '', env)}/{repo}"
    with tempfile.TemporaryDirectory() as tmp:
        out = a.out or Path(tmp)
        tables = open_tables.export(out / open_tables.PREFIX)
        if not tables:
            print("no open tables found", file=sys.stderr)
            return 2
        sums = "".join(f"{sha256_file(out / t['path'])}  {t['name']}.parquet\n" for t in tables)
        (out / open_tables.PREFIX / "SHA256SUMS").write_text(sums, encoding="utf-8")
        (out / "README.md").write_text(open_tables.compose(published_card(repo), tables, repo), encoding="utf-8")
        size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
        print(f"{repo}: {len(tables)} tables, {sum(t['rows'] for t in tables)} rows, {size / 1e6:.1f} MB")
        if a.dry_run:
            return 0
        token = resolve_setting("HF_TOKEN", "", env)
        if not token:
            print("HF_TOKEN is empty in .env", file=sys.stderr)
            return 2
        from huggingface_hub import HfApi

        HfApi(token=token).upload_folder(repo_id=repo, repo_type="dataset", folder_path=str(out), path_in_repo=".", allow_patterns=["README.md", f"{open_tables.PREFIX}/*"],
                                         delete_patterns=[f"{open_tables.PREFIX}/*"], commit_message="Open tables: typed Parquet and new dataset card")
        print(f"published: https://huggingface.co/datasets/{repo}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
