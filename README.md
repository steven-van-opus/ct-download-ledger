# Download Ledger

Download a known group of creative assets over HTTPS and keep only the files whose SHA-256 digests match your manifest. Good for receiving a client handoff or rebuilding the assets used in a video export.

## Run the example

Requires Python 3.11 or newer. Run these from this folder.

```sh
python3 ledger.py example.json --out example-downloads
python3 ledger.py example.json --out example-downloads
python3 -m unittest -v
```

The first run downloads two small text fixtures. The second verifies what is already there and skips the transfers. Each manifest object has a `file` (simple filename), `url` (direct HTTPS link), and `sha256` (the publisher's expected digest). Get the digest from your publisher or generate it from your own known-good source with `shasum -a 256 filename`. A checksum verifies that the bytes match that source. Use a trusted source for the digest.

A failed transfer or hash check leaves no finished file. If you run it again after an interruption, verified files are skipped and incomplete files start from the beginning. The output directory must support hard links. This example handles direct HTTPS files.

This original Creators Toolbox project was inspired by the download-management workflow of [Ghost Downloader](https://github.com/XiaoYouChR/Ghost-Downloader-3).
