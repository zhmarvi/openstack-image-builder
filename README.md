# openstack-image-builder

Build custom Linux and Windows images for OpenStack Glance from upstream, open sources.

- **Debian 13 (trixie), Ubuntu 24.04**: upstream cloud images customized with `virt-customize`. (first)
- **Rocky 9/10, AlmaLinux 9/10**: upstream GenericCloud images customized with `virt-customize`. (second)
- **Windows Server 2022/2025**: Packer + VirtIO drivers + Cloudbase-Init, from licensed or evaluation ISOs. (later)

## Layout

```
catalog/           Declarative image definitions (YAML), one per image
  linux/ windows/
src/oib/           Python orchestration: fetch, verify, render, build, test, publish
packer/            Packer templates (windows/ required, linux/ for installer-based builds)
ansible/           Deferred (virt-customize does not use it)
templates/         Jinja2 templates rendered by Python (Autounattend.xml, cloud.cfg, ...)
windows/           Windows-only assets: unattend fragments, PowerShell, driver notes
scripts/           Thin bash wrappers; guest/ holds scripts run inside images
tests/             Unit tests (pytest) and image smoke tests
docs/              Conventions, architecture decision records (adr/)
.github/workflows/ CI
cache/ output/ work/   (git-ignored) downloads, finished images, scratch space
```

See [docs/CONVENTIONS.md](docs/CONVENTIONS.md) for when to use bash, Python, Ansible or Jinja.

## Status
Python tooling (`oib fetch|plan|build`) exists for the Linux path and has unit tests. `virt-customize` builds have not been run yet (needs a Linux host or the Docker image: `make build IMAGE=debian-13`). Windows entries are placeholders.
