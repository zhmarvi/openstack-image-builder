from __future__ import annotations

import argparse
import os
import shlex
import sys
from pathlib import Path

from . import build as build_mod
from . import catalog
from . import fetch as fetch_mod

ROOT = catalog.ROOT
# Override where large files go: OIB_CACHE (downloads), OIB_WORK (scratch), OIB_OUTPUT (images).
CACHE = Path(os.environ.get("OIB_CACHE", ROOT / "cache"))
WORK = Path(os.environ.get("OIB_WORK", ROOT / "work"))
OUTPUT = Path(os.environ.get("OIB_OUTPUT", ROOT / "output"))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="oib")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, help_ in (("fetch", "download and verify the upstream image"),
                        ("build", "fetch, then customize with virt-customize"),
                        ("plan", "print the virt-customize command without running it")):
        sp = sub.add_parser(name, help=help_)
        sp.add_argument("image", help="catalog name, e.g. debian-13")
    args = p.parse_args(argv)

    try:
        entry = catalog.load(args.image)
        if args.cmd == "plan":
            cmd = build_mod.virt_customize_args(entry, Path(f"work/{entry['name']}.qcow2"), ROOT)
            print(shlex.join(cmd))
            return 0
        path, sha = fetch_mod.fetch(entry, CACHE)
        print(f"verified {path.name} {sha}")
        if args.cmd == "build":
            out = build_mod.build(entry, path, sha, WORK, OUTPUT, ROOT)
            print(f"built {out}")
    except (catalog.CatalogError, fetch_mod.VerifyError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
