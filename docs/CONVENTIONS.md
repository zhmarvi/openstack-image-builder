# Conventions: which tool for which job

| Use | When | Do not use for |
|-----|------|----------------|
| **Bash** (`scripts/`, `scripts/guest/`) | Thin glue: call a tool, set env, under ~30 lines, no parsing of structured data. Must pass `shellcheck`, start with `set -euo pipefail`. | Parsing YAML/JSON, checksum/GPG logic, retries, anything with branching state. |
| **Python** (`src/oib/`) | Orchestration: read the catalog, download, verify checksums/signatures, render templates, drive Packer/libguestfs, upload to Glance (openstacksdk), test. | Configuring software inside a guest. |
| **Ansible** (`ansible/`) | Deferred. `virt-customize` cannot run playbooks against an offline image. Reconsider only if a build needs a booted guest (then via Packer). | Anything in the `virt-customize` path. |
| **Jinja2** (`templates/`) | Rendering files that vary per image: `Autounattend.xml`, `cloud.cfg`, Packer var files. Rendered by Python. | Logic. Keep templates to variable substitution and simple conditionals. |
| **Packer HCL** (`packer/`) | Windows installs, and Linux builds that need a real boot (installer-based). | Offline tweaks of an existing cloud image. |
| **PowerShell** (`windows/scripts/`) | Windows guest setup: Cloudbase-Init, VirtIO drivers, sysprep, updates. | Anything run on the build host. |

## Rules
1. Catalog YAML is data only. Behaviour lives in code.
2. Linux images are built by customizing an upstream cloud image offline with `virt-customize` (libguestfs). It needs a Linux build host with libguestfs-tools and qemu-img; on macOS, run it in a Linux VM or container. Use diskimage-builder only when no suitable upstream image exists.
3. Every download is verified (checksum, and GPG where upstream signs). No unverified inputs.
4. No secrets, ISOs, or images in git. Credentials come from env or `clouds.yaml`.
5. Pin upstream versions/URLs in the catalog; record source URL, checksum, commit, and tool versions in a `MANIFEST.json` next to each artefact.
6. Windows images: build only from media you are licensed to use (e.g. Microsoft Evaluation Center ISOs, or your own volume-licence media). Do not redistribute.
