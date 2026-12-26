#!/bin/sh
# Opens the Arch desktop. The DS menu comes back when you tap Quit or press the power button.
mkdir -p /tmp/card
grep -q ' /tmp/card ' /proc/mounts || mount -L arch /tmp/card || mount /dev/mmcblk2p2 /tmp/card
exec sh /tmp/card/run.sh desk
