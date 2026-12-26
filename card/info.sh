#!/bin/sh
# Prints screen, touch and software details. Changes nothing.
exec 2>/dev/null
python3 -V; tr '\0' '\n' </etc/hostname
for d in /sys/class/drm/card*-*; do echo "$d $(cat $d/status) $(head -1 $d/modes)"; done
ls -d /dev/dri/* /dev/fb* /dev/uinput /dev/input/event*
grep -E '^(N|H)' /proc/bus/input/devices
for x in weston weston-terminal foot sway cage fbterm; do command -v $x; done
ls /usr/lib/libSDL2* /usr/lib/libwayland-client* /usr/lib/libmali* /usr/lib/libgbm*
(ps -ef || ps) | grep -vE '\[|grep|sshd'
for p in $(pidof weston); do tr '\0' '\n' </proc/$p/environ | grep -E 'XDG|WAYLAND'; done
ls -d /run/user/*/* /run/wayland* /var/run/wayland*; ls /mnt/mmc /mnt/mmc/Roms/APPS /mnt/mod/ctrl
