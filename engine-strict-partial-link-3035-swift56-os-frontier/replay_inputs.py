"""Verified read-only ZIP replay for the exact 3.50.3 strict link experiment.

Local ZIPs are input bytes, not replacement provenance. Historical metadata
comes only from the immutable previous output ZIP, pinned independently.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import zipfile

CAP = 600_000_000
RECEIPT_ID = 18337320300
RECEIPT_SHA = "598c39744d7494d9ea95e89ee8a96e1fe8ac0682f91a117bc5978114bf6a85e2"
RECEIPT_BYTES = 767_590
REPO = "CaiJingLong/ios-ci-linux-lab"


class ReplayError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise ReplayError(message)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate manifest key: {key}")
        result[key] = value
    return result


def _check_digest(digest):
    require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest),
            "invalid expected SHA-256")


def _check_meta(m, aid, digest, expected_size, run, head):
    require(isinstance(m, dict) and type(m.get("id")) is int and m["id"] == aid,
            f"artifact {aid}: unexpected ID")
    require(m.get("expired") is False and m.get("digest") == "sha256:" + digest,
            f"artifact {aid}: unexpected receipt expiry or digest")
    size = m.get("size_in_bytes")
    require(type(size) is int and 0 < size <= CAP, f"artifact {aid}: bad size")
    if expected_size is not None:
        require(size == expected_size, f"artifact {aid}: expected size mismatch")
    if run is not None or head is not None:
        workflow = m.get("workflow_run")
        require(isinstance(workflow, dict), f"artifact {aid}: missing workflow")
        if run is not None:
            require(type(workflow.get("id")) is int and workflow["id"] == run,
                    f"artifact {aid}: workflow run mismatch")
        if head is not None:
            require(workflow.get("head_sha") == head, f"artifact {aid}: head mismatch")
    return size


def _open_regular(path):
    # Reject symlinks/FIFOs/devices before opening; O_NOFOLLOW and O_NONBLOCK
    # also exclude race-time substitution by symlink or blocking FIFO.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        require(stat.S_ISREG(os.fstat(fd).st_mode), f"not a regular ZIP file: {path}")
        return os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise


def _verified_copy(src, dst, size, digest):
    h = hashlib.sha256()
    n = 0
    with tempfile.NamedTemporaryFile(dir=dst.parent, prefix=".artifact-", delete=False) as temp:
        part = Path(temp.name)
        try:
            while True:
                chunk = src.read(1 << 20)
                if not chunk:
                    break
                n += len(chunk)
                require(n <= size, f"artifact {dst.stem}: size exceeds receipt")
                h.update(chunk)
                temp.write(chunk)
            require(n == size and h.hexdigest() == digest,
                    f"artifact {dst.stem}: ZIP size or SHA-256 mismatch")
            temp.flush()
            os.replace(part, dst)
        finally:
            part.unlink(missing_ok=True)


class ArtifactInputs:
    def __init__(self, root, *, local_dir=None, receipt_zip=None,
                 offline_only=False, cap=CAP, receipt_sha=RECEIPT_SHA,
                 receipt_bytes=RECEIPT_BYTES, receipt_id=RECEIPT_ID):
        self.root = Path(root)
        self.local_dir = Path(local_dir) if local_dir else None
        self.offline_only = offline_only
        self.cap = cap
        self.downloaded = 0
        self.inputs = {}
        self.sources = {}
        self.historical = {}
        require(type(cap) is int and 0 < cap <= CAP, "invalid artifact cap")
        require(not offline_only or self.local_dir is not None,
                "offline-only replay needs a local ZIP directory")
        require((self.local_dir is None) == (receipt_zip is None),
                "local ZIP directory and verified prior output ZIP must be provided together")
        if self.local_dir is not None:
            require(self.local_dir.is_dir(), "local ZIP directory missing")
            require(self.root.resolve() != self.local_dir.resolve(),
                    "working root must be distinct from preserved ZIP directory")
            receipt_zip = Path(receipt_zip)
            require(receipt_zip.name == f"{receipt_id}.zip", "prior output ZIP identity mismatch")
            _check_digest(receipt_sha)
            with _open_regular(receipt_zip) as f:
                require(os.fstat(f.fileno()).st_size == receipt_bytes,
                        "prior output ZIP size mismatch")
                data = f.read(receipt_bytes + 1)
            require(len(data) == receipt_bytes and hashlib.sha256(data).hexdigest() == receipt_sha,
                    "prior output ZIP SHA-256 or size mismatch")
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                require(z.namelist().count("verified-artifact-inputs.json") == 1,
                        "prior output must contain one input receipt")
                m = json.loads(z.read("verified-artifact-inputs.json"),
                               object_pairs_hook=_unique_object)
            require(isinstance(m, dict) and m, "empty/malformed input receipt")
            for key, value in m.items():
                require(re.fullmatch("[1-9][0-9]*", key), "bad artifact ID key")
                aid = int(key)
                digest = value.get("digest", "") if isinstance(value, dict) else ""
                require(isinstance(digest, str) and digest.startswith("sha256:"),
                        f"artifact {aid}: malformed historical digest")
                _check_digest(digest[7:])
                _check_meta(value, aid, digest[7:], None, None, None)
                self.historical[aid] = value
            self.receipt_id = receipt_id
            self.receipt_sha = receipt_sha

    @classmethod
    def from_env(cls, root):
        mode = os.environ.get("ENGINE_REPLAY_OFFLINE_ONLY", "0")
        require(mode in ("0", "1"), "ENGINE_REPLAY_OFFLINE_ONLY must be 0 or 1")
        return cls(root,
                   local_dir=os.environ.get("ENGINE_REPLAY_ARTIFACT_DIR"),
                   receipt_zip=os.environ.get("ENGINE_REPLAY_RECEIPT_ZIP"),
                   offline_only=mode == "1")

    def _budget(self, aid, size):
        require(self.downloaded + size <= self.cap,
                f"artifact {aid}: cumulative replay cap exceeded")

    def fetch(self, aid, digest, expected_size=None, run=None, head=None):
        require(type(aid) is int and aid > 0, "invalid artifact ID")
        _check_digest(digest)
        p = self.root / f"{aid}.zip"
        if aid in self.inputs:
            _check_meta(self.inputs[aid], aid, digest, expected_size, run, head)
            require(p.is_file(), f"artifact {aid}: cached scratch ZIP unavailable")
            return p

        if self.local_dir is not None:
            try:
                src = _open_regular(self.local_dir / f"{aid}.zip")
            except FileNotFoundError:
                src = None
            # Only a genuinely missing file may fall back; a present but bad
            # file, bad receipt, or wrong ID must fail closed.
            if src is not None:
                with src:
                    require(aid in self.historical, f"artifact {aid}: absent from pinned receipt")
                    m = self.historical[aid]
                    size = _check_meta(m, aid, digest, expected_size, run, head)
                    self._budget(aid, size)
                    require(os.fstat(src.fileno()).st_size == size,
                            f"artifact {aid}: local ZIP size mismatch")
                    _verified_copy(src, p, size, digest)
                source = {"source": "verified-local-exact-zip",
                          "receipt_artifact_id": self.receipt_id,
                          "receipt_sha256": self.receipt_sha}
            else:
                require(not self.offline_only, f"artifact {aid}: missing local ZIP in offline-only mode")
                m, size, source = self._remote(aid, digest, expected_size, run, head, p)
        else:
            m, size, source = self._remote(aid, digest, expected_size, run, head, p)

        self.downloaded += size
        self.inputs[aid] = m  # original GitHub metadata, never fabricate fresh expiry
        self.sources[aid] = source
        print("VERIFIED_READ_ONLY_INPUT", aid, size, "total", self.downloaded,
              source["source"], flush=True)
        return p

    def _remote(self, aid, digest, expected_size, run, head, p):
        api = f"repos/{REPO}/actions/artifacts/{aid}"
        m = json.loads(subprocess.check_output(["gh", "api", api], timeout=60))
        size = _check_meta(m, aid, digest, expected_size, run, head)
        self._budget(aid, size)
        if self.local_dir is not None and aid in self.historical:
            historical_size = _check_meta(self.historical[aid], aid, digest,
                                          expected_size, run, head)
            require(size == historical_size, f"artifact {aid}: live/receipt size mismatch")
            # When the strict call did not require run or head, don't allow a
            # live identity to silently disagree with historical metadata.
            require(m.get("workflow_run") == self.historical[aid].get("workflow_run"),
                    f"artifact {aid}: live/receipt workflow provenance mismatch")
        # Remote branch retains the authenticated GH API and checks exact ZIP.
        with tempfile.NamedTemporaryFile(dir=self.root, prefix=".remote-", delete=False) as f:
            part = Path(f.name)
            try:
                subprocess.run(["gh", "api", api + "/zip"], stdout=f,
                               check=True, timeout=240)
                f.flush()
                require(part.stat().st_size == size, f"artifact {aid}: remote ZIP size mismatch")
                with part.open("rb") as downloaded:
                    require(hashlib.file_digest(downloaded, "sha256").hexdigest() == digest,
                            f"artifact {aid}: remote ZIP SHA-256 mismatch")
                os.replace(part, p)
            finally:
                part.unlink(missing_ok=True)
        return m, size, {"source": "github-live-verified-zip"}
