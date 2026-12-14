#!/usr/bin/env bash
# Boot a Windows image once (copy-on-write overlay, image is not modified) with an
# OpenStack config drive (config-2) and wait for Cloudbase-Init, which logs to COM1, to
# read the metadata and finish its plugins. Windows reboots during first boot, so poll.
# usage: boot-test-windows.sh <image.qcow2> [timeout-seconds]
set -euo pipefail
img=$(realpath "$1"); timeout_s=${2:-5400}
work=$(mktemp -d "${OIB_WORK:-/tmp}/boot-test-win.XXXXXX")
qpid=""
# shellcheck disable=SC2329  # invoked by the EXIT trap
cleanup() { if [ -n "$qpid" ]; then kill "$qpid" 2>/dev/null || true; fi; rm -rf "$work"; }
trap cleanup EXIT

mkdir -p "$work/cd/openstack/latest"
cat > "$work/cd/openstack/latest/meta_data.json" <<'JSON'
{"uuid": "6f1d2b5e-0000-4000-8000-0000000000aa", "hostname": "oib-test", "name": "oib-test",
 "launch_index": 0, "availability_zone": "nova", "meta": {}}
JSON
xorriso -as mkisofs -quiet -V config-2 -J -R -o "$work/config.iso" "$work/cd"
qemu-img create -q -f qcow2 -b "$img" -F qcow2 "$work/overlay.qcow2"
accel=tcg; [ -w /dev/kvm ] && accel=kvm

qemu-system-x86_64 -machine "pc,accel=$accel" -cpu max -smp 2 -m 4096 \
  -drive "file=$work/overlay.qcow2,if=virtio" -drive "file=$work/config.iso,media=cdrom" \
  -device virtio-serial -chardev "socket,id=qga,path=$work/qga.sock,server=on,wait=off" \
  -device virtserialport,chardev=qga,name=org.qemu.guest_agent.0 \
  -nic user,model=virtio-net-pci -display none -serial "file:$work/serial.log" &
qpid=$!

end=$((SECONDS + timeout_s))
while [ $SECONDS -lt $end ] && kill -0 "$qpid" 2>/dev/null; do
  if grep -aq "Plugins execution done" "$work/serial.log" 2>/dev/null; then
    if grep -aq "ConfigDriveService" "$work/serial.log"; then
      cp "$work/serial.log" "${OIB_WORK:-/tmp}/boot-test-$(basename "$img" .qcow2).log"
      echo "PASS $img"; exit 0
    fi
  fi
  sleep 20
done
cp "$work/serial.log" "${OIB_WORK:-/tmp}/boot-test-failed.log" 2>/dev/null || true
echo "FAIL $img (serial log: ${OIB_WORK:-/tmp}/boot-test-failed.log)"
exit 1
