#!/bin/sh
# Called from the end of /mnt/mod/ctrl/autostart, which the DS runs before its menu loop.
# Holds the DS menu back while the Arch desktop is open; when the desktop closes (Quit or the power button)
# or fails, this returns and the DS starts its menu as usual.
# The desktop itself is normally started earlier by /etc/init.d/S55arch; if not, it is started here.
# Skip it: put a file named NO_DESK in the root of the SD card.
nmcli networking on >/dev/null 2>&1   # the DS switches networking off just before this
if [ -e /mnt/sdcard/NO_DESK ]; then pkill -f 'card/desk.py'; exit 0; fi
if [ -e /tmp/desk.early ]; then
  while [ -e /tmp/desk.early ]; do sleep 1; done
  exit 0
fi
mkdir -p /tmp/card
grep -q " /tmp/card " /proc/mounts || mount -L arch /tmp/card || mount /dev/mmcblk2p2 /tmp/card || exit 0
[ -f /tmp/card/run.sh ] && sh /tmp/card/run.sh desk
exit 0
