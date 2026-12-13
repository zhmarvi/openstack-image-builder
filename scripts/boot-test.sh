#!/usr/bin/env bash
# Boot an image once in QEMU (copy-on-write overlay, image is not modified) with a NoCloud
# seed and check the serial console for a marker written by cloud-init. Uses KVM if present.
# usage: boot-test.sh <image.qcow2> [timeout-seconds]
set -euo pipefail
img=$(realpath "$1"); timeout_s=${2:-900}
work=$(mktemp -d "${OIB_WORK:-/tmp}/boot-test.XXXXXX"); trap 'rm -rf "$work"' EXIT
cat > "$work/user-data" <<'UD'
#cloud-config
runcmd:
  - [sh, -c, "echo OIB-BOOT-OK ga=$(systemctl is-active qemu-guest-agent) > /dev/ttyS0"]
power_state: {mode: poweroff, timeout: 30, condition: true}
UD
printf 'instance-id: oib-test\nlocal-hostname: oib-test\n' > "$work/meta-data"
cloud-localds "$work/seed.iso" "$work/user-data" "$work/meta-data"
qemu-img create -q -f qcow2 -b "$img" -F qcow2 "$work/overlay.qcow2"
accel=tcg; [ -w /dev/kvm ] && accel=kvm
timeout "$timeout_s" qemu-system-x86_64 -machine "q35,accel=$accel" -cpu max -smp 2 -m 2048 \
  -drive "file=$work/overlay.qcow2,if=virtio" -drive "file=$work/seed.iso,if=virtio,format=raw" \
  -device virtio-serial -chardev "socket,id=qga,path=$work/qga.sock,server=on,wait=off" \
  -device virtserialport,chardev=qga,name=org.qemu.guest_agent.0 \
  -nic user,model=virtio-net-pci -display none -serial "file:$work/serial.log" -no-reboot || true
if grep -q 'OIB-BOOT-OK ga=active' "$work/serial.log"; then echo "PASS $img"; else
  cp "$work/serial.log" "${OIB_WORK:-/tmp}/boot-test-failed.log"
  echo "FAIL $img (serial log: ${OIB_WORK:-/tmp}/boot-test-failed.log)"; grep -a 'OIB-BOOT' "$work/serial.log" || true
  exit 1; fi
