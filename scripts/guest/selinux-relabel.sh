#!/bin/sh
# Runs inside the image (virt-customize --run) as the LAST step.
# virt-customize relabels with the libguestfs appliance's setfiles. Ubuntu/Debian
# appliances do not ship it, so virt-customize silently falls back to /.autorelabel,
# and files replaced by package updates (e.g. glibc's ld.so) boot unlabeled: EL10 then
# cannot exec anything. Relabel with the guest's own setfiles and policy instead.
set -eu
. /etc/selinux/config
setfiles -F -e /proc -e /sys -e /dev -e /run \
  "/etc/selinux/${SELINUXTYPE}/contexts/files/file_contexts" /
rm -f /.autorelabel
