#!/bin/sh
# Opens an Arch Linux terminal on both screens. The DS menu comes back when it closes.
mkdir -p /tmp/card
grep -q ' /tmp/card ' /proc/mounts || mount -L arch /tmp/card || mount /dev/mmcblk2p2 /tmp/card
exec sh /tmp/card/run.sh term
