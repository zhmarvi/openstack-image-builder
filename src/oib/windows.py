"""Windows builds: render the config CD, then run Packer (QEMU builder)."""
from __future__ import annotations

import os
import secrets
import shutil
import string
import subprocess
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .build import _require, _tool_version, finalize, output_paths

# Drive letters Windows Setup may give the config CD (the install ISO is usually D:).
CD_LETTERS = ["D", "E", "F", "G"]
# Paths copied from the virtio-win ISO. {os} is build.virtio_os, e.g. 2k22 or 2k25.
VIRTIO_DRIVER_DIRS = ["viostor", "vioscsi", "NetKVM", "Balloon", "vioserial"]
# Only the guest agent: the all-in-one virtio-win-guest-tools.exe reinstalls NetKVM, which
# takes the NIC down until a reboot and strands the build.
VIRTIO_FILES = ["guest-agent/qemu-ga-x86_64.msi"]


def admin_password(length: int = 24) -> str:
    """Random build-only password that satisfies Windows complexity rules."""
    alphabet = string.ascii_letters + string.digits
    body = "".join(secrets.choice(alphabet) for _ in range(length - 4))
    return body + "aZ9!"


def render_unattend(entry: dict, root: Path, password: str) -> str:
    b = entry["build"]
    tpl = Path(b["unattend_template"])
    env = Environment(loader=FileSystemLoader(str(root / tpl.parent)), undefined=StrictUndefined,
                      autoescape=False, keep_trailing_newline=True)
    return env.get_template(tpl.name).render(
        name=entry["name"],
        locale=b.get("locale", "en-US"),
        image_index=b["image_index"],
        cd_letters=CD_LETTERS,
        admin_password=password,
    )


def extract_virtio(virtio_iso: Path, virtio_os: str, dest: Path) -> None:
    """Copy only the drivers this Windows version needs out of the virtio-win ISO."""
    (dest / "virtio").mkdir(parents=True, exist_ok=True)
    pairs = [(f"/{d}/{virtio_os}/amd64", dest / "virtio" / d) for d in VIRTIO_DRIVER_DIRS]
    pairs += [(f"/{f}", dest / Path(f).name) for f in VIRTIO_FILES]
    for src, dst in pairs:
        subprocess.run(["xorriso", "-osirrox", "on", "-indev", str(virtio_iso),
                        "-extract", src, str(dst)], check=True, capture_output=True)
        # xorriso restores the ISO's read-only modes, which blocks the next extraction
        # into the same parent and later cleanup.
        _make_writable(dest)


def _make_writable(path: Path) -> None:
    for p in [path, *path.rglob("*")]:
        p.chmod(0o700 if p.is_dir() else 0o600)


def _remove(path: Path) -> None:
    if path.exists():
        _make_writable(path)
        shutil.rmtree(path)


def build_cd(entry: dict, root: Path, virtio_iso: Path, cd_dir: Path, password: str) -> None:
    _remove(cd_dir)
    cd_dir.mkdir(parents=True, mode=0o700)
    unattend = cd_dir / "Autounattend.xml"
    unattend.touch(mode=0o600)
    unattend.write_text(render_unattend(entry, root, password))
    for script in sorted((root / "windows" / "scripts").glob("*.ps1")):
        shutil.copy(script, cd_dir / script.name)
    extract_virtio(virtio_iso, entry["build"]["virtio_os"], cd_dir)


def packer_vars(entry: dict, iso: Path, iso_sha: str, cd_dir: Path, packer_out: Path,
                accel: str) -> list[str]:
    b = entry["build"]
    values = {
        "iso_path": str(iso),
        "iso_checksum": f"sha256:{iso_sha}",
        "cd_dir": str(cd_dir),
        "output_dir": str(packer_out),
        "vm_name": entry["name"],
        "disk_size": b["disk_size"],
        "accelerator": accel,
        "timeout": b.get("timeout", "4h" if accel == "kvm" else "24h"),
    }
    out: list[str] = []
    for k, v in values.items():
        out += ["-var", f"{k}={v}"]
    return out


def build(entry: dict, iso: Path, iso_sha: str, virtio_iso: Path, virtio_sha: str,
          work: Path, output: Path, root: Path) -> Path:
    _require("packer", "qemu-img", "qemu-system-x86_64", "xorriso")
    accel = "kvm" if os.access("/dev/kvm", os.W_OK) else "tcg"
    work.mkdir(parents=True, exist_ok=True)
    cd_dir = work / f"{entry['name']}-cd"
    packer_out = work / f"{entry['name']}-packer"
    if packer_out.exists():  # Packer refuses to reuse an output directory
        shutil.rmtree(packer_out)
    _, final = output_paths(entry, output)

    password = admin_password()
    # Password goes through the environment, never argv (visible in ps).
    env = {**os.environ, "PKR_VAR_admin_password": password, "TMPDIR": str(work.resolve()),
           "PACKER_LOG": os.environ.get("PACKER_LOG", "0")}
    template = str(root / entry["build"]["template"])
    try:
        build_cd(entry, root, virtio_iso, cd_dir, password)
        subprocess.run(["packer", "init", template], check=True, env=env)
        subprocess.run(["packer", "build",
                        *packer_vars(entry, iso, iso_sha, cd_dir, packer_out, accel), template],
                       check=True, env=env)
    finally:
        _remove(cd_dir)  # holds the rendered password

    src, vio = entry["source"], entry["virtio"]
    final = finalize(
        entry, packer_out / f"{entry['name']}.qcow2", final,
        {"iso": {"url": src["url"], "sha256": iso_sha},
         "virtio_win": {"url": vio["url"], "sha256": virtio_sha}},
        {"packer": _tool_version(["packer", "version"]), "accelerator": accel},
    )
    shutil.rmtree(packer_out, ignore_errors=True)
    return final
