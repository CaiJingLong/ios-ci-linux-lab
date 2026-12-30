#!/usr/bin/env python3
"""Read-only evidence inventory for independently produced Engine stages."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import zipfile

catalog, output = map(pathlib.Path, sys.argv[1:3])
cfg = json.loads(catalog.read_text())
assert cfg["repository"] == "CaiJingLong/ios-ci-linux-lab"
assert cfg["sdk"]["included"] is False
assert len({e["artifact_id"] for e in cfg["inputs"]}) == len(cfg["inputs"])
output.mkdir(parents=True, exist_ok=True)

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

checked = []
with tempfile.TemporaryDirectory(prefix="verified-engine-artifacts-") as d:
    temp = pathlib.Path(d)
    for e in cfg["inputs"]:
        aid = int(e["artifact_id"])
        base = f"repos/{cfg['repository']}/actions/artifacts/{aid}"
        meta = json.loads(subprocess.check_output(["gh", "api", base], timeout=90))
        assert meta["id"] == aid and meta["name"] == e["name"]
        assert meta["workflow_run"]["id"] == e["run_id"]
        assert meta["workflow_run"]["head_sha"] == e["producer_head"]
        assert meta["digest"] == "sha256:" + e["zip_sha256"]
        assert meta["size_in_bytes"] == e["zip_size"]
        assert not meta["expired"], aid
        p = temp / f"{aid}.zip"
        with p.open("wb") as f:
            subprocess.run(["gh", "api", base + "/zip"], stdout=f, check=True, timeout=240)
        assert p.stat().st_size == e["zip_size"] and sha(p) == e["zip_sha256"]
        # Inspect the verified archive without extracting or executing any content.
        with zipfile.ZipFile(p) as z:
            members = z.infolist()
            assert len({x.filename for x in members}) == len(members), aid
            inventory = [{"path": x.filename, "size": x.file_size, "crc32": f"{x.CRC:08x}"} for x in members]
            assert inventory, aid
        checked.append({**e, "expires_at": meta["expires_at"], "member_count": len(inventory),
                        "zip_members": inventory, "zip_digest_verified": True})
        print(f"VERIFIED {aid} {e['stage']} {e['role']} ZIP_SHA256={e['zip_sha256']} members={len(inventory)}",
              flush=True)
        p.unlink()
report = {**cfg, "inputs": checked, "verified_count": len(checked),
          "compilation_invocations": 0, "link_attempted": False}
(output / "verified-engine-stage-index.json").write_text(json.dumps(report, indent=2)+"\n")
print(f"ENGINE_STAGE_ARTIFACTS_VERIFIED {len(checked)} / {len(cfg['inputs'])}")
