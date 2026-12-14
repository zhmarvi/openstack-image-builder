# openstack-image-builder

Build custom Linux and Windows images for OpenStack Glance from upstream, open sources.

| Image | Source | Method |
|---|---|---|
| Debian 13 (trixie), Ubuntu 24.04 | upstream cloud images | `virt-customize` |
| Rocky 9/10, AlmaLinux 9/10 | upstream GenericCloud images | `virt-customize` |
| Windows Server 2022/2025 | Microsoft Evaluation Center ISOs + virtio-win | Packer (QEMU) + Cloudbase-Init |

## Layout

```
catalog/           Declarative image definitions (YAML), one per image
  linux/ windows/
src/oib/           Python orchestration: fetch, verify, build (virt-customize / packer)
packer/windows/    Packer template for Windows
templates/windows/ Autounattend.xml Jinja template (rendered by Python)
windows/scripts/   PowerShell run inside Windows during the build
scripts/           boot tests (bash); guest/ holds scripts run inside Linux images
tests/             Unit tests (pytest)
docs/              Conventions, architecture decision records (adr/)
ansible/           Deferred (virt-customize does not use it)
cache/ output/ work/   (git-ignored) downloads, finished images, scratch space
```

See [docs/CONVENTIONS.md](docs/CONVENTIONS.md) for when to use bash, Python, Ansible or Jinja.

## Build host

A Linux host (tested on Ubuntu 26.04) with:

```
apt-get install libguestfs-tools qemu-utils qemu-system-x86 cloud-image-utils xorriso ntfs-3g python3-venv
# Windows builds also need Packer >= 1.16 (https://releases.hashicorp.com/packer/)
```

On Ubuntu, make the kernels readable for libguestfs:
`for k in /boot/vmlinuz-*; do dpkg-statoverride --update --add root root 0644 "$k"; done`.

`/dev/kvm` is strongly recommended. Without it everything runs under TCG emulation: Linux
builds take 2-25 minutes each and a Windows build takes about 1.5-2 hours.

## Usage

```
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
export OIB_CACHE=/data/cache OIB_OUTPUT=/data/output OIB_WORK=/mnt/oib-work   # optional

.venv/bin/oib plan  rocky-10              # print the build command
.venv/bin/oib build rocky-10              # fetch + verify checksum + build
.venv/bin/oib verify rocky-10             # offline checks on the latest build
scripts/boot-test.sh output/rocky-10/rocky-10-*.qcow2                 # Linux: cloud-init + qemu-ga
scripts/boot-test-windows.sh output/windows-server-2022/*.qcow2       # Windows: Cloudbase-Init
```

Each build writes `<name>-<date>.qcow2`, a `.sha256` sidecar and a `.MANIFEST.json`
(sources, checksums, tool versions) to `$OIB_OUTPUT/<name>/`. Glance properties for the
upload are in the catalog entry (`glance:`).

## What `oib verify` and the boot tests check

- All images: qcow2 format, `qemu-img check`, sha256 sidecar, manifest present.
- Linux: os-release matches the catalog, empty `/etc/machine-id`, cloud-init and qemu-ga
  installed. Rocky/Alma also: every boot entry's `root=` points at the image's root
  filesystem, no pending `/.autorelabel`, key binaries carry SELinux labels.
- Windows: product matches, image is generalized (`State.ini`), Cloudbase-Init, qemu-ga,
  viostor and netkvm present, no build scripts or logs left behind.
- Boot tests boot a throwaway overlay: Linux with a NoCloud seed (cloud-init must run
  and qemu-ga must be active); Windows with an OpenStack config drive (Cloudbase-Init must
  read it and finish its plugins).

## Notes from testing

- **RPM kernels:** `virt-customize --update` installs a new kernel whose boot entry gets
  the libguestfs appliance's command line (no `root=`). `scripts/guest/rhel-pin-kernel-cmdline.sh`
  pins `/etc/kernel/cmdline` first.
- **SELinux:** `--selinux-relabel` is a no-op in guestfs-tools 1.54, and the automatic
  relabel needs `setfiles` in the appliance, which Ubuntu does not ship. It silently falls
  back to `/.autorelabel`, and Rocky 10 then cannot exec anything at boot.
  `scripts/guest/selinux-relabel.sh` relabels with the guest's own `setfiles`.
- **Windows drivers:** `virtio-win-guest-tools.exe` reinstalls NetKVM, which takes the NIC
  down until a reboot and strands Packer's WinRM session. Drivers are staged with
  `pnputil` and only the qemu-ga MSI is installed.
- **Windows access:** the build Administrator password is random per build, passed via
  `PKR_VAR_admin_password`, and the account is disabled before sysprep. WinRM HTTP/Basic is
  closed again before sysprep. Cloudbase-Init creates the `Admin` login user from metadata.
- **Windows licensing:** evaluation media expire after 180 days. Use your own licensed
  media and keys for production and do not redistribute built images.

## Not done yet

- GPG verification of upstream checksum files (checksums are fetched over HTTPS only).
- `oib publish` (upload to Glance with openstacksdk).
- UEFI boot for Windows (images are BIOS; `hw_firmware_type: bios`).
- Windows updates during the build.
- `docker/Dockerfile` and `make build` are untested and cover only the Linux path; all
  testing so far ran directly on an Ubuntu 26.04 host.
