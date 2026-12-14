"""Post-build checks on a finished image (offline, via qemu-img and libguestfs)."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

QEMU_GA = ("/usr/sbin/qemu-ga", "/usr/bin/qemu-ga")


def _run(cmd: list[str]) -> str:
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def _guestfish(image: Path, *args: str) -> str:
    return _run(["guestfish", "--ro", "-a", str(image), "-i", *args]).strip()


def latest_image(output: Path, name: str) -> Path:
    found = sorted((output / name).glob(f"{name}-*.qcow2"))
    if not found:
        raise FileNotFoundError(f"no built image for {name} in {output}")
    return found[-1]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def _root_uuid(image: Path) -> str:
    """UUID of the filesystem libguestfs mounts at / when inspecting the image."""
    for line in _guestfish(image, "mountpoints").splitlines():
        dev, _, mnt = line.partition(": ")
        if mnt.strip() == "/":
            return _guestfish(image, "vfs-uuid", dev.strip())
    raise RuntimeError("could not determine root filesystem")


# Files that package updates replace and that must be labelled for the guest to boot.
SELINUX_PROBES = ("/usr/lib/systemd/systemd", "/usr/lib64/ld-linux-x86-64.so.2", "/usr/bin/bash")


def _check_selinux_labels(image: Path) -> list[str]:
    """Images must ship fully labelled (no first-boot relabel; see selinux-relabel.sh)."""
    fails = []
    if _guestfish(image, "is-file", "/.autorelabel") == "true":
        fails.append("/.autorelabel present (labels were not applied at build time)")
    for path in SELINUX_PROBES:
        try:
            _guestfish(image, "lgetxattr", path, "security.selinux")
        except subprocess.CalledProcessError:
            fails.append(f"{path} has no SELinux label")
    return fails


def _check_bls_entries(image: Path) -> list[str]:
    """Every non-rescue boot entry must point root= at this image's root filesystem.

    Guards against kernel-install copying the libguestfs appliance cmdline
    (see scripts/guest/rhel-pin-kernel-cmdline.sh).
    """
    entries = _guestfish(image, "glob-expand", "/boot/loader/entries/*.conf").splitlines()
    if not entries:
        return ["no BLS boot entries found"]
    want = f"root=UUID={_root_uuid(image)}"
    fails = []
    for e in entries:
        if "rescue" in e:
            continue
        opts = [ln for ln in _guestfish(image, "cat", e).splitlines() if ln.startswith("options")]
        if not opts or want not in opts[0].split():
            fails.append(f"boot entry {e.rsplit('/', 1)[-1]} lacks {want} (would not boot)")
    return fails


def _check_linux(entry: dict, image: Path) -> list[str]:
    fails = []
    props = entry["glance"]["properties"]
    osr = dict(
        line.split("=", 1)
        for line in _guestfish(image, "cat", "/etc/os-release").splitlines()
        if "=" in line
    )
    osr = {k: v.strip('"') for k, v in osr.items()}
    if osr.get("ID") != props["os_distro"]:
        fails.append(f"os-release ID {osr.get('ID')!r} != {props['os_distro']!r}")
    if not osr.get("VERSION_ID", "").startswith(props["os_version"]):
        fails.append(f"os-release VERSION_ID {osr.get('VERSION_ID')!r} != {props['os_version']!r}")
    if _guestfish(image, "filesize", "/etc/machine-id") != "0":
        fails.append("/etc/machine-id is not empty (clones would share an ID)")
    if not any(_guestfish(image, "is-file", p) == "true" for p in QEMU_GA):
        fails.append("qemu-ga not installed")
    if _guestfish(image, "is-file", "/usr/bin/cloud-init") != "true":
        fails.append("cloud-init not installed")
    if entry["family"] == "rhel":
        fails += _check_bls_entries(image)
        fails += _check_selinux_labels(image)
    return fails


# Windows paths (relative to C:), checked case-insensitively.
WIN_REQUIRED = {
    "Cloudbase-Init": "/Program Files/Cloudbase Solutions/Cloudbase-Init/Python/Scripts/cloudbase-init.exe",
    "qemu-ga": "/Program Files/Qemu-ga/qemu-ga.exe",
}
# VirtIO drivers Windows needs to boot from a virtio disk and reach the network.
WIN_DRIVERS = ("viostor", "netkvm")


def _win_driver_installed(image: Path, name: str) -> bool:
    """Server 2022 copies drivers to System32\\drivers; Server 2025 runs them from the
    DriverStore (FileRepository\\<name>.inf_amd64_<hash>\\<name>.sys). Accept either."""
    if _win_exists(image, f"/Windows/System32/drivers/{name}.sys"):
        return True
    repo = _win_path(image, "/Windows/System32/DriverStore/FileRepository")
    return bool(_guestfish(image, "glob-expand", f"{repo}/{name}.inf_amd64_*/{name}.sys"))
# Build-time files that must not ship (they reveal or re-open build access).
WIN_FORBIDDEN = ("/Windows/Temp/oib-sysprep.ps1", "/Windows/Temp/oib-first-logon.log")


def _win_path(image: Path, path: str) -> str:
    return _guestfish(image, "case-sensitive-path", path)


def _win_exists(image: Path, path: str) -> bool:
    try:
        return _guestfish(image, "is-file", _win_path(image, path)) == "true"
    except subprocess.CalledProcessError:  # a parent directory is missing
        return False


def _check_windows(entry: dict, image: Path) -> list[str]:
    fails = []
    root = _guestfish(image, "inspect-get-roots").splitlines()[0]
    product = _guestfish(image, "inspect-get-product-name", root)
    if entry["glance"]["properties"]["os_version"] not in product:
        fails.append(f"product {product!r} does not match os_version")
    state = _guestfish(image, "cat", _win_path(image, "/Windows/Setup/State/State.ini"))
    if "IMAGE_STATE_GENERALIZE_RESEAL_TO_OOBE" not in state:
        fails.append("image is not generalized (sysprep did not complete)")
    for what, path in WIN_REQUIRED.items():
        if not _win_exists(image, path):
            fails.append(f"{what} missing ({path})")
    for name in WIN_DRIVERS:
        if not _win_driver_installed(image, name):
            fails.append(f"{name} driver not installed")
    for path in WIN_FORBIDDEN:
        if _win_exists(image, path):
            fails.append(f"build artefact left in image: {path}")
    return fails


def verify(entry: dict, image: Path) -> list[str]:
    """Return a list of failure messages; empty means the image passed."""
    fails: list[str] = []

    info = json.loads(_run(["qemu-img", "info", "--output=json", str(image)]))
    if info["format"] != entry["glance"]["disk_format"]:
        fails.append(f"format is {info['format']}, expected {entry['glance']['disk_format']}")
    chk = subprocess.run(
        ["qemu-img", "check", str(image)], check=False, capture_output=True, text=True
    )
    if chk.returncode != 0:
        fails.append(f"qemu-img check failed: {chk.stdout.strip()[-200:]}")

    sidecar = image.with_name(image.name + ".sha256")
    if not sidecar.exists():
        fails.append("missing .sha256 sidecar")
    elif sidecar.read_text().split()[0] != sha256_file(image):
        fails.append("sha256 does not match sidecar")
    if not image.with_name(image.name + ".MANIFEST.json").exists():
        fails.append("missing MANIFEST.json")

    try:
        if entry["family"] == "windows":
            fails += _check_windows(entry, image)
        else:
            fails += _check_linux(entry, image)
    except subprocess.CalledProcessError as e:
        fails.append(f"guest inspection failed: {(e.stderr or '').strip()[-200:]}")
    return fails
