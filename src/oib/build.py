"""Translate a catalog entry into qemu-img / virt-customize invocations."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .verify import sha256_file


def _repo_path(script: str, repo_root: Path) -> str:
    path = (repo_root / script).resolve()
    if repo_root.resolve() not in path.parents:
        raise ValueError(f"script outside repo: {script}")
    return str(path)


def virt_customize_args(entry: dict, image: Path, repo_root: Path) -> list[str]:
    b = entry["build"]
    args = ["virt-customize", "-a", str(image)]
    for script in b.get("pre_update_scripts", []):
        args += ["--run", _repo_path(script, repo_root)]
    if b.get("update"):
        args.append("--update")
    if b.get("install"):
        args += ["--install", ",".join(b["install"])]
    if b.get("uninstall"):
        args += ["--uninstall", ",".join(b["uninstall"])]
    for src_dest in b.get("copy_in", []):
        args += ["--copy-in", src_dest]
    for cmd in b.get("run_commands", []):
        args += ["--run-command", cmd]
    for script in b.get("run_scripts", []):
        args += ["--run", _repo_path(script, repo_root)]
    for svc in b.get("enable_services", []):
        args += ["--run-command", f"systemctl enable {svc}"]
    if b.get("truncate_machine_id"):
        args += ["--truncate", "/etc/machine-id"]
    if b.get("selinux_relabel"):
        args.append("--selinux-relabel")
    return args


def glance_properties_args(entry: dict) -> list[str]:
    g = entry["glance"]
    out = ["--disk-format", g["disk_format"], "--container-format", g["container_format"]]
    for k, v in g.get("properties", {}).items():
        out += ["--property", f"{k}={v}"]
    return out


def build(entry: dict, source: Path, sha: str, work: Path, output: Path, root: Path) -> Path:
    for tool in ("qemu-img", "virt-customize"):
        if not shutil.which(tool):
            raise RuntimeError(f"{tool} not found; run on a Linux host with libguestfs-tools")
    work.mkdir(parents=True, exist_ok=True)
    # libguestfs writes its appliance overlay to TMPDIR; keep it on the scratch disk.
    env = {**os.environ, "TMPDIR": str(work.resolve())}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    out_dir = output / entry["name"]
    out_dir.mkdir(parents=True, exist_ok=True)
    scratch = work / f"{entry['name']}.qcow2"
    final = out_dir / f"{entry['name']}-{stamp}.qcow2"

    subprocess.run(["qemu-img", "convert", "-O", "qcow2", str(source), str(scratch)], check=True)
    size = entry["build"].get("disk_size")
    if size:
        subprocess.run(["qemu-img", "resize", str(scratch), size], check=True)
    subprocess.run(virt_customize_args(entry, scratch, root), check=True, env=env)
    subprocess.run(["qemu-img", "convert", "-c", "-O", "qcow2", str(scratch), str(final)],
                   check=True)
    scratch.unlink()
    (out_dir / f"{final.name}.sha256").write_text(f"{sha256_file(final)}  {final.name}\n")

    manifest = {
        "name": entry["name"],
        "built_at": datetime.now(timezone.utc).isoformat(),
        "source": {"url": entry["source"]["url"], entry["source"]["checksum_algo"]: sha},
        "build": entry["build"],
        "glance": entry["glance"],
        "oib_version": __version__,
        "virt_customize": subprocess.run(["virt-customize", "--version"], check=False,
                                         capture_output=True, text=True).stdout.strip(),
    }
    (out_dir / f"{final.name}.MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return final
