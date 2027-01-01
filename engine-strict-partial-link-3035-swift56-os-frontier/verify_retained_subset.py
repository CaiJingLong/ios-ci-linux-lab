#!/usr/bin/env python3
"""Validate an authorized local subset without compiler, GH credentials, or link."""
import argparse
import json
from pathlib import Path
import re
import tempfile
import zipfile

from replay_inputs import ArtifactInputs, RECEIPT_ID, require

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("artifact_dir", type=Path, help="directory with original ID.zip files")
    p.add_argument("receipt_zip", type=Path, help="exact immutable 18337320300.zip")
    args = p.parse_args()
    ids = []
    for path in args.artifact_dir.glob("*.zip"):
        require(re.fullmatch(r"[1-9][0-9]*", path.stem), f"not an original ID.zip: {path.name}")
        aid = int(path.stem)
        if aid != RECEIPT_ID:
            ids.append(aid)
    require(ids, "no input ZIPs present")
    with tempfile.TemporaryDirectory(prefix="flutter-replay-verify-") as td:
        r = ArtifactInputs(Path(td), local_dir=args.artifact_dir,
                           receipt_zip=args.receipt_zip, offline_only=True)
        for aid in sorted(ids):
            require(aid in r.historical, f"artifact {aid}: absent from pinned receipt")
            m = r.historical[aid]
            w = m["workflow_run"]
            scratch = r.fetch(aid, m["digest"][7:], m["size_in_bytes"],
                              w["id"], w["head_sha"])
            with zipfile.ZipFile(scratch) as z:
                require(z.testzip() is None, f"artifact {aid}: failed ZIP CRC")
            scratch.unlink()
        print(json.dumps({"historical_receipt_count": len(r.historical),
                          "verified_local_count": len(r.inputs),
                          "verified_local_bytes": r.downloaded,
                          "receipt_id": r.receipt_id,
                          "receipt_sha256": r.receipt_sha,
                          "missing_local_ids": sorted(set(r.historical)-set(r.inputs)),
                          "full_link_run": False}, indent=2))

if __name__ == "__main__":
    main()
