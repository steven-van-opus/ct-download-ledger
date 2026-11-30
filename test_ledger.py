import hashlib
import io
from pathlib import Path
import tempfile
import unittest

from ledger import Asset, HTTPSRedirect, download, read_manifest


class LedgerTest(unittest.TestCase):
    def test_example_manifest(self):
        assets = read_manifest(Path("example.json"))
        self.assertEqual([x.name for x in assets], ["export-note.txt", "palette.txt"])
        for asset in assets:
            self.assertEqual(asset.digest, hashlib.sha256((Path("examples") / asset.name).read_bytes()).hexdigest())

    def test_integrity_retry_and_cleanup(self):
        payload = b"Studio preview"
        asset = Asset("preview.txt", "https://example.org/preview.txt", hashlib.sha256(payload).hexdigest())
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            with self.assertRaisesRegex(ValueError, "mismatch"):
                download(asset, target, lambda *_, **__: io.BytesIO(b"wrong bytes"))
            self.assertEqual(list(target.iterdir()), [])
            self.assertEqual(download(asset, target, lambda *_, **__: io.BytesIO(payload)), "downloaded and verified")
            self.assertEqual(download(asset, target, None), "already verified")
            (target / asset.name).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "existing file"):
                download(asset, target, None)

    def test_redirect_requires_https(self):
        with self.assertRaisesRegex(ValueError, "redirected"):
            HTTPSRedirect().redirect_request(None, None, 302, "", None, "http://example.org/file")


if __name__ == "__main__":
    unittest.main()
