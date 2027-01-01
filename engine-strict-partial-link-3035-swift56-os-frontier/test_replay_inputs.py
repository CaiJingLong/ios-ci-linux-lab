"""Synthetic tests for exact local replay and unmodified remote fallback."""
import hashlib
import io
import json
import pathlib
import tempfile
import unittest
from unittest import mock
import zipfile

from replay_inputs import ArtifactInputs, ReplayError

def sha(data):
    return hashlib.sha256(data).hexdigest()

def make_zip(name, data):
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        z.writestr(name, data)
    return f.getvalue()

class TestReplay(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.temp.name)
        self.local = self.base / "retained"
        self.root = self.base / "work"
        self.local.mkdir()
        self.root.mkdir()
        self.data = make_zip("payload", b"retained bytes")
        self.digest = sha(self.data)
        self.head = "a"*40
        self.receipt_id = 1000
        self.receipt = self.local / "1000.zip"
        self.source = self.local / "17.zip"
        self.source.write_bytes(self.data)
        self.m = {"id": 17, "expired": False,
                  "size_in_bytes": len(self.data), "digest": "sha256:"+self.digest,
                  "workflow_run": {"id": 305, "head_sha": self.head}}
        self.set_receipt({"17": self.m})

    def tearDown(self):
        self.temp.cleanup()

    def set_receipt(self, data):
        self.receipt_bytes = make_zip("verified-artifact-inputs.json",
                                      json.dumps(data).encode())
        self.receipt.write_bytes(self.receipt_bytes)

    def replay(self, **kw):
        args = dict(local_dir=self.local, receipt_zip=self.receipt,
                    offline_only=True, receipt_id=self.receipt_id,
                    receipt_sha=sha(self.receipt_bytes),
                    receipt_bytes=len(self.receipt_bytes))
        args.update(kw)
        return ArtifactInputs(self.root, **args)

    def fetch(self, r, **kw):
        args = dict(aid=17, digest=self.digest, expected_size=len(self.data),
                    run=305, head=self.head)
        args.update(kw)
        return r.fetch(**args)

    def test_local_exact_copy_and_no_network(self):
        with mock.patch("replay_inputs.subprocess.check_output") as net:
            r = self.replay()
            p = self.fetch(r)
            self.assertEqual(p.read_bytes(), self.data)
            self.assertEqual(r.sources[17]["source"], "verified-local-exact-zip")
            self.assertEqual(r.inputs[17], self.m)
            self.assertEqual(self.fetch(r), p)
            self.assertEqual(r.downloaded, len(self.data))
            net.assert_not_called()
        p.unlink()
        self.assertEqual(self.source.read_bytes(), self.data)

    def test_wrong_input_digest(self):
        with self.assertRaises(ReplayError):
            self.fetch(self.replay(), digest="f"*64)

    def test_wrong_input_size(self):
        with self.assertRaises(ReplayError):
            self.fetch(self.replay(), expected_size=len(self.data)+1)

    def test_wrong_run(self):
        with self.assertRaises(ReplayError):
            self.fetch(self.replay(), run=304)

    def test_wrong_head(self):
        with self.assertRaises(ReplayError):
            self.fetch(self.replay(), head="b"*40)

    def test_wrong_id_even_if_same_bytes(self):
        self.source.rename(self.local / "18.zip")
        with self.assertRaises(ReplayError):
            self.fetch(self.replay(), aid=18)

    def test_corrupt_present_local_no_fallback(self):
        self.source.write_bytes(b"q"*len(self.data))
        with mock.patch("replay_inputs.subprocess.check_output") as net:
            with self.assertRaises(ReplayError):
                self.fetch(self.replay(offline_only=False))
            net.assert_not_called()
        self.assertFalse((self.root/"17.zip").exists())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_truncated_present_local_no_fallback(self):
        self.source.write_bytes(self.data[:-1])
        with mock.patch("replay_inputs.subprocess.check_output") as net:
            with self.assertRaises(ReplayError):
                self.fetch(self.replay(offline_only=False))
            net.assert_not_called()

    def test_missing_offline_fails_without_network(self):
        self.source.unlink()
        with mock.patch("replay_inputs.subprocess.check_output") as net:
            with self.assertRaises(ReplayError):
                self.fetch(self.replay())
            net.assert_not_called()

    def test_missing_only_valid_live_fallback(self):
        self.source.unlink()
        def download(*args, **kwargs):
            kwargs["stdout"].write(self.data)
        with mock.patch("replay_inputs.subprocess.check_output", return_value=json.dumps(self.m).encode()) as net, mock.patch("replay_inputs.subprocess.run", side_effect=download):
            r = self.replay(offline_only=False)
            self.assertEqual(self.fetch(r).read_bytes(), self.data)
            self.assertEqual(r.sources[17]["source"], "github-live-verified-zip")
            self.assertEqual(r.downloaded, len(self.data))
            net.assert_called_once()

    def test_live_bad_zip_fails(self):
        def download(*args, **kwargs):
            kwargs["stdout"].write(b"q"*len(self.data))
        with mock.patch("replay_inputs.subprocess.check_output", return_value=json.dumps(self.m).encode()), mock.patch("replay_inputs.subprocess.run", side_effect=download):
            r = ArtifactInputs(self.root)
            with self.assertRaises(ReplayError):
                self.fetch(r)
            self.assertEqual(list(self.root.iterdir()), [])

    def test_default_live_valid(self):
        def download(*args, **kwargs):
            kwargs["stdout"].write(self.data)
        with mock.patch("replay_inputs.subprocess.check_output", return_value=json.dumps(self.m).encode()), mock.patch("replay_inputs.subprocess.run", side_effect=download):
            r = ArtifactInputs(self.root)
            self.assertEqual(self.fetch(r).read_bytes(), self.data)
            self.assertEqual(r.sources[17]["source"], "github-live-verified-zip")

    def test_wrong_receipt_pin(self):
        with self.assertRaises(ReplayError):
            self.replay(receipt_sha="0"*64)

    def test_wrong_receipt_filename(self):
        wrong = self.local/"1001.zip"
        wrong.write_bytes(self.receipt_bytes)
        with self.assertRaises(ReplayError):
            self.replay(receipt_zip=wrong)

    def test_receipt_mismatched_internal_id(self):
        self.set_receipt({"18": self.m})
        with self.assertRaises(ReplayError):
            self.replay()

    def test_wrong_receipt_run(self):
        self.m["workflow_run"]["id"] = 306
        self.set_receipt({"17":self.m})
        with self.assertRaises(ReplayError):
            self.fetch(self.replay())

    def test_source_symlink_rejected_without_fallback(self):
        target = self.local/"physical.zip"
        self.source.rename(target)
        self.source.symlink_to(target)
        with mock.patch("replay_inputs.subprocess.check_output") as net:
            with self.assertRaises(OSError):
                self.fetch(self.replay(offline_only=False))
            net.assert_not_called()

    def test_cap_includes_local(self):
        with self.assertRaises(ReplayError):
            self.fetch(self.replay(cap=len(self.data)-1))

    def test_source_directory_not_work_root(self):
        with self.assertRaises(ReplayError):
            self.replay(local_dir=self.root, receipt_zip=self.receipt)

    def test_pair_required(self):
        with self.assertRaises(ReplayError):
            ArtifactInputs(self.root, local_dir=self.local)

if __name__ == "__main__":
    unittest.main()
