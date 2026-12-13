"""Load and validate catalog entries."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

# Repo root: $OIB_ROOT, else the current directory (the container mounts the repo at /repo).
ROOT = Path(os.environ.get("OIB_ROOT", Path.cwd())).resolve()
CATALOG_DIR = ROOT / "catalog"

COMMON = ("name", "family", "source", "build", "glance")
# Per build method: required keys per section.
METHODS: dict[str, dict[str, tuple[str, ...]]] = {
    "virt-customize": {"source": ("url", "checksum_algo")},
    "packer": {
        "source": ("url", "filename", "checksum_algo", "checksum"),
        "virtio": ("url", "filename", "checksum_algo", "checksum"),
        "build": ("template", "unattend_template", "image_index", "virtio_os", "disk_size"),
    },
}


class CatalogError(Exception):
    pass


def load(name: str, catalog_dir: Path = CATALOG_DIR) -> dict[str, Any]:
    matches = list(catalog_dir.glob(f"*/{name}.yaml"))
    if len(matches) != 1:
        raise CatalogError(f"expected one catalog file for {name!r}, found {len(matches)}")
    entry = yaml.safe_load(matches[0].read_text())
    validate(entry)
    return entry


def validate(entry: dict[str, Any]) -> None:
    for key in COMMON:
        if key not in entry:
            raise CatalogError(f"missing {key}")
    method = entry["build"].get("method")
    if method not in METHODS:
        raise CatalogError(f"unsupported build method {method!r}")
    for section, keys in METHODS[method].items():
        node = entry.get(section)
        if not isinstance(node, dict):
            raise CatalogError(f"missing section {section!r}")
        for key in keys:
            if node.get(key) in (None, ""):
                raise CatalogError(f"missing {section}.{key}")
    src = entry["source"]
    if method == "virt-customize" and not (src.get("checksum_url") or src.get("checksum")):
        raise CatalogError("source needs checksum_url or checksum")
