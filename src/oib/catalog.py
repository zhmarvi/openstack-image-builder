"""Load and validate catalog entries."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

# Repo root: $OIB_ROOT, else the current directory (the container mounts the repo at /repo).
ROOT = Path(os.environ.get("OIB_ROOT", Path.cwd())).resolve()
CATALOG_DIR = ROOT / "catalog"

REQUIRED = {
    "": ("name", "family", "source", "build", "glance"),
    "source": ("url", "checksum_url", "checksum_algo"),
    "build": ("method",),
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
    for section, keys in REQUIRED.items():
        node = entry if not section else entry.get(section)
        if not isinstance(node, dict):
            raise CatalogError(f"missing section {section!r}")
        for key in keys:
            if key not in node:
                raise CatalogError(f"missing {section + '.' if section else ''}{key}")
    if entry["build"]["method"] != "virt-customize":
        raise CatalogError(f"unsupported build method {entry['build']['method']!r}")
