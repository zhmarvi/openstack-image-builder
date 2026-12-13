# Build environment for virt-customize (libguestfs needs a Linux kernel in /boot and, ideally, /dev/kvm).
FROM debian:trixie-slim
ENV DEBIAN_FRONTEND=noninteractive LIBGUESTFS_BACKEND=direct
RUN apt-get update && apt-get install -y --no-install-recommends \
      libguestfs-tools qemu-utils linux-image-amd64 python3 python3-venv python3-pip ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && chmod 0644 /boot/vmlinuz-* 
WORKDIR /src
COPY pyproject.toml ./
COPY src ./src
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir .
ENV PATH=/opt/venv/bin:$PATH
# The repo (catalog/, scripts/) is bind-mounted at /repo at run time.
WORKDIR /repo
ENTRYPOINT ["oib"]
