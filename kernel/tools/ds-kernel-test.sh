#!/bin/sh
# Runs ON THE DS (stock system). Puts a test kernel into the RECOVERY partition (mmcblk1p4) and boots it once.
# The normal boot partition (p3) is never touched; a normal restart or a power cycle returns to the stock kernel.
#
#   ds-kernel-test.sh write   <new.fit> <p4-backup.img>   check, back up, write p4, read it back
#   ds-kernel-test.sh boot                                restart ONCE into the recovery partition (our kernel)
#   ds-kernel-test.sh restore <p4-backup.img>             put the original recovery partition back
#
# Needs the exact p4 backup file the PC made, and refuses to write if p4 is not what that backup says.
P4=/dev/mmcblk1p4
WANT_SIZE=134217728
die() { echo "STOP: $*" >&2; exit 1; }
chk_dev() { [ -b "$P4" ] || die "$P4 missing"; [ "$(blockdev --getsize64 $P4)" = "$WANT_SIZE" ] || die "$P4 is not 128 MB"; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
case "$1" in
write)
  FIT=$2; BAK=$3; chk_dev
  [ -f "$FIT" ] && [ -f "$BAK" ] || die "need <new.fit> <p4-backup.img>"
  [ "$(stat -c %s "$BAK")" = "$WANT_SIZE" ] || die "backup is not 128 MB"
  FS=$(stat -c %s "$FIT"); [ "$FS" -le "$WANT_SIZE" ] || die "image bigger than p4"
  [ "$(dd if=$P4 bs=1M 2>/dev/null | sha256sum | cut -d' ' -f1)" = "$(sha "$BAK")" ] || die "p4 differs from the backup, not writing"
  echo "p4 matches the backup, writing $FS bytes"
  dd if="$FIT" of=$P4 bs=1M conv=fsync 2>&1 | tail -1; sync
  [ "$(dd if=$P4 bs=1M count=$(( FS / 1048576 + 1 )) 2>/dev/null | head -c $FS | sha256sum | cut -d' ' -f1)" = "$(sha "$FIT")" ] && echo "read-back OK: p4 now holds the test image" || die "READ-BACK FAILED, restore with: $0 restore <backup>"
  ;;
boot)
  chk_dev; sync
  # one-shot request: the boot loader reads it once and clears it; reboot-mode writes it into a PMU register (no flash)
  exec python3 - <<'PY'
import ctypes
libc = ctypes.CDLL(None, use_errno=True)
# LINUX_REBOOT magic1, magic2, CMD_RESTART2 with the "recovery" command string
r = libc.syscall(142, 0xfee1dead, 672274793, 0xA1B2C3D4, ctypes.c_char_p(b"recovery"))
print("reboot returned", r, ctypes.get_errno())
PY
  ;;
restore)
  BAK=$2; chk_dev
  [ -f "$BAK" ] && [ "$(stat -c %s "$BAK")" = "$WANT_SIZE" ] || die "need the 128 MB p4 backup"
  dd if="$BAK" of=$P4 bs=1M conv=fsync 2>&1 | tail -1; sync
  [ "$(dd if=$P4 bs=1M 2>/dev/null | sha256sum | cut -d' ' -f1)" = "$(sha "$BAK")" ] && echo "p4 restored and verified" || die "restore verify FAILED"
  ;;
*) sed -n 2,9p "$0"; exit 2 ;;
esac
