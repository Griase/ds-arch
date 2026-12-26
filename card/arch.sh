#!/bin/sh
# Opens Arch Linux from the arch folder next to this file. Optional: -c 'command'
D=$(cd "$(dirname "$0")" && pwd)/arch
m() { p=$D/$1; shift; grep -q " $p " /proc/mounts || mount "$@" $p; }
m proc -t proc proc
m sys -t sysfs sysfs
m dev/pts -o bind /dev/pts
m dev/shm -t tmpfs -o size=128m shm
cat /etc/resolv.conf >$D/etc/resolv.conf
cp -L /etc/localtime $D/etc/localtime 2>/dev/null  # same clock and time zone as the DS
exec chroot $D /usr/bin/env -i HOME=/root TERM=${TERM:-linux} PATH=/usr/bin /usr/bin/bash -l "$@"
