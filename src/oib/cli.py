from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
from pathlib import Path

from . import build as build_mod
from . import catalog
from . import fetch as fetch_mod
from . import verify as verify_mod

ROOT = catalog.ROOT
# Override where large files go: OIB_CACHE (downloads), OIB_WORK (scratch), OIB_OUTPUT (images).
CACHE = Path(os.environ.get("OIB_CACHE", ROOT / "cache"))
WORK = Path(os.environ.get("OIB_WORK", ROOT / "work"))
OUTPUT = Path(os.environ.get("OIB_OUTPUT", ROOT / "output"))


def _plan(entry: dict) -> str:
    if entry["build"]["method"] == "packer":
        from . import windows

        src = entry["source"]
        args = windows.packer_vars(entry, CACHE / src["filename"], src["checksum"],
                                   WORK / f"{entry['name']}-cd", WORK / f"{entry['name']}-packer",
                                   "kvm" if os.access("/dev/kvm", os.W_OK) else "tcg")
        return shlex.join(["packer", "build", *args, str(ROOT / entry["build"]["template"])])
    return shlex.join(build_mod.virt_customize_args(entry, WORK / f"{entry['name']}.qcow2", ROOT))


def _build(entry: dict) -> Path:
    path, sha = fetch_mod.fetch(entry, CACHE)
    print(f"verified {path.name} {sha}")
    if entry["build"]["method"] == "packer":
        from . import windows

        vio, vio_sha = fetch_mod.fetch_artifact(entry["virtio"], CACHE)
        print(f"verified {vio.name} {vio_sha}")
        return windows.build(entry, path, sha, vio, vio_sha, WORK, OUTPUT, ROOT)
    return build_mod.build(entry, path, sha, WORK, OUTPUT, ROOT)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="oib")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, help_ in (("fetch", "download and verify the upstream image or ISO"),
                        ("build", "fetch, then build (virt-customize or packer)"),
                        ("verify", "check the latest built image for this name"),
                        ("plan", "print the build command without running it")):
        sp = sub.add_parser(name, help=help_)
        sp.add_argument("image", help="catalog name, e.g. debian-13")
    args = p.parse_args(argv)

    try:
        entry = catalog.load(args.image)
        if args.cmd == "plan":
            print(_plan(entry))
        elif args.cmd == "verify":
            img = verify_mod.latest_image(OUTPUT, entry["name"])
            fails = verify_mod.verify(entry, img)
            for f in fails:
                print(f"FAIL {entry['name']}: {f}", file=sys.stderr)
            print(f"{'FAIL' if fails else 'PASS'} {img}")
            return 1 if fails else 0
        elif args.cmd == "fetch":
            path, sha = fetch_mod.fetch(entry, CACHE)
            print(f"verified {path.name} {sha}")
            if "virtio" in entry:
                vio, vio_sha = fetch_mod.fetch_artifact(entry["virtio"], CACHE)
                print(f"verified {vio.name} {vio_sha}")
        else:
            print(f"built {_build(entry)}")
    except (catalog.CatalogError, fetch_mod.VerifyError, RuntimeError, FileNotFoundError,
            subprocess.CalledProcessError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
