#!/bin/sh
# Boots straight into the Arch desktop BEFORE the DS menu starts.
# Installed as /mnt/mod/ctrl/archdesk.sh and called from the end of /mnt/mod/ctrl/autostart,
# which loadapp.sh runs before its menu loop. When the desktop closes (Quit or the power
# button) or fails, this returns and loadapp.sh starts the DS menu as usual.
# Skip it: put a file named NO_DESK in the root of the SD card.
[ -e /mnt/sdcard/NO_DESK ] && exit 0
mkdir -p /tmp/card
grep -q " /tmp/card " /proc/mounts || mount -L arch /tmp/card || mount /dev/mmcblk2p2 /tmp/card || exit 0
[ -f /tmp/card/run.sh ] && sh /tmp/card/run.sh desk
exit 0
