"""Download upstream images and verify them against upstream checksum files."""
from __future__ import annotations

import hashlib
import re
import urllib.request
from pathlib import Path

CHUNK = 1024 * 1024


class VerifyError(Exception):
    pass


def parse_checksums(text: str, algo: str) -> dict[str, str]:
    """Parse GNU (`<hex>  <file>`, `<hex> *<file>`) and BSD (`SHA256 (<file>) = <hex>`) lists.

    Lines that are not checksum entries (PGP armour, comments) are ignored.
    """
    out: dict[str, str] = {}
    bsd = re.compile(rf"^{algo}\s*\((.+)\)\s*=\s*([0-9a-fA-F]+)\s*$", re.IGNORECASE)
    gnu = re.compile(r"^([0-9a-fA-F]{32,})\s+\*?(\S.*)$")
    for line in text.splitlines():
        line = line.strip()
        if m := bsd.match(line):
            out[m.group(1)] = m.group(2).lower()
        elif m := gnu.match(line):
            out[m.group(2)] = m.group(1).lower()
    return out


def expected_hash(checksums: dict[str, str], filename: str) -> str:
    if filename in checksums:
        return checksums[filename]
    if len(checksums) == 1:  # some upstreams publish a single-entry file under a different name
        return next(iter(checksums.values()))
    raise VerifyError(f"{filename} not found in checksum file")


def file_hash(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with path.open("rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def _download(url: str, dest: Path) -> None:
    if not url.startswith("https://"):
        raise VerifyError(f"refusing non-HTTPS url: {url}")
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=60) as r, tmp.open("wb") as f:
        while chunk := r.read(CHUNK):
            f.write(chunk)
    tmp.replace(dest)


def fetch_artifact(spec: dict, cache_dir: Path) -> tuple[Path, str]:
    """Download one artefact and verify it. Return (path, hex digest).

    The expected digest comes from `checksum` (pinned in the catalog) or is looked up in
    the upstream `checksum_url` file, which is re-read on every run.
    """
    algo = spec["checksum_algo"]
    filename = spec.get("filename") or spec["url"].rsplit("/", 1)[-1]
    cache_dir.mkdir(parents=True, exist_ok=True)
    if spec.get("checksum"):
        want = spec["checksum"].lower()
    else:
        if not spec["checksum_url"].startswith("https://"):
            raise VerifyError("refusing non-HTTPS checksum url")
        with urllib.request.urlopen(spec["checksum_url"], timeout=60) as r:
            sums = parse_checksums(r.read().decode(), algo)
        want = expected_hash(sums, filename)

    dest = cache_dir / filename
    if not dest.exists() or file_hash(dest, algo) != want:
        _download(spec["url"], dest)
    got = file_hash(dest, algo)
    if got != want:
        dest.unlink()
        raise VerifyError(f"{algo} mismatch for {filename}: expected {want}, got {got}")
    return dest, got


def fetch(entry: dict, cache_dir: Path) -> tuple[Path, str]:
    """Fetch and verify the entry's main source image or ISO."""
    return fetch_artifact(entry["source"], cache_dir)
