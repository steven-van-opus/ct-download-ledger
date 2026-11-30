#!/usr/bin/env python3
"""Download a manifest of HTTPS assets and verify their SHA-256 digests."""
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import tempfile
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener


@dataclass(frozen=True)
class Asset:
    name: str
    url: str
    digest: str


def valid_url(value):
    if not isinstance(value, str) or any(char.isspace() for char in value):
        return False
    parts = urlsplit(value)
    return parts.scheme == "https" and bool(parts.hostname) and not (
        parts.username or parts.password or parts.fragment
    )


def read_manifest(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty JSON array.")
    seen = set()
    assets = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Expected an object for each asset.")
        name = row.get("file")
        url = row.get("url")
        digest = row.get("sha256")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", name) or name.endswith("."):
            raise ValueError("Each file needs a simple filename containing only ASCII letters, digits, dots, dashes, or underscores.")
        if name.casefold() in seen:
            raise ValueError(f"Duplicate output filename: {name}")
        if not valid_url(url):
            raise ValueError(f"{name}: expected a direct HTTPS URL without credentials or fragments.")
        if not isinstance(digest, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
            raise ValueError(f"{name}: expected a 64-character SHA-256 digest.")
        assets.append(Asset(name, url, digest.lower()))
        seen.add(name.casefold())
    return assets


class HTTPSRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not valid_url(newurl):
            raise ValueError("The server redirected outside HTTPS or included credentials.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def digest_file(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def download(asset, target_dir, fetch):
    target = target_dir / asset.name
    if target.is_symlink():
        raise ValueError("The output is a symbolic link.")
    if target.exists():
        if target.is_file() and digest_file(target) == asset.digest:
            return "already verified"
        raise ValueError("An existing file does not match the expected digest. Move it before retrying.")

    digest = hashlib.sha256()
    pending = None
    try:
        with tempfile.NamedTemporaryFile(dir=target_dir, prefix=".ledger-", delete=False) as output:
            pending = Path(output.name)
            with fetch(asset.url, timeout=30) as response:
                while block := response.read(256 * 1024):
                    output.write(block)
                    digest.update(block)
        if digest.hexdigest() != asset.digest:
            raise ValueError("SHA-256 mismatch.")
        # Publish atomically on the same filesystem without replacing another download.
        target.hardlink_to(pending)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)
    return "downloaded and verified"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", type=Path, default=Path("downloads"))
    args = parser.parse_args(argv)
    try:
        assets = read_manifest(args.manifest)
        args.out.mkdir(parents=True, exist_ok=True)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    opener = build_opener(HTTPSRedirect())
    successes = 0
    for asset in assets:
        try:
            print(f"{asset.name}: {download(asset, args.out, opener.open)}")
            successes += 1
        except (OSError, URLError, ValueError) as error:
            print(f"{asset.name}: {error}")
    print(f"{successes}/{len(assets)} assets verified")
    return 0 if successes == len(assets) else 1


if __name__ == "__main__":
    raise SystemExit(main())
