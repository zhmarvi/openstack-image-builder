#!/bin/sh
# Runs inside the image (virt-customize --run) BEFORE package updates.
# Without /etc/kernel/cmdline, kernel-install copies /proc/cmdline into new BLS entries.
# Under virt-customize that is the libguestfs appliance's cmdline (no root=), so the
# updated kernel would not boot. Pin the cmdline from the image's existing kernel entry.
set -eu
[ -s /etc/kernel/cmdline ] && exit 0
entry=$(ls /boot/loader/entries/*.conf 2>/dev/null | grep -v rescue | head -n 1)
[ -n "$entry" ] || { echo "no BLS entry found" >&2; exit 1; }
opts=$(sed -n 's/^options[[:space:]]\{1,\}//p' "$entry")
case "$opts" in *root=*) ;; *) echo "existing entry has no root=: $opts" >&2; exit 1 ;; esac
printf '%s\n' "$opts" > /etc/kernel/cmdline
