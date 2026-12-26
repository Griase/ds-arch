#!/bin/sh
[ "$CLEAN" ] || exec env -i CLEAN=1 HOME=/root TERM=linux /bin/bash -lc "exec sh '$0'"
# YouTube on the DS's own screens.
B=$(cd "$(dirname "$0")" && pwd)
export XDG_RUNTIME_DIR=/var/run WAYLAND_DISPLAY=wayland-0 SDL_VIDEODRIVER=wayland SDL_TOUCH_MOUSE_EVENTS=0
export YT_CA="$B/arch/etc/ssl/certs/ca-certificates.crt"
exec >"$B/yt.log" 2>&1
swapon "$B/swap" 2>/dev/null
stop() { chroot "$B/arch" /usr/bin/pkill -f '^Xvfb :2 |^mpv --idle --force'; }
stop  # leftovers from a crash
# The DS's PulseAudio listens on /tmp/pulse-socket (see /etc/pulse/client.conf)
SOUND=/tmp/pulse-socket; [ -S $SOUND ] || SOUND=$(find /run /tmp /root/.config/pulse -xdev -maxdepth 3 -name native -type s | head -1)
echo "sound: $SOUND"
rm -rf "$B/arch/dev/shm/yt"
sh "$B/arch.sh" -c "
  rm -rf /tmp/.X2-lock /tmp/.X11-unix/X2 /dev/shm/yt; mkdir -p /dev/shm/yt
  Xvfb :2 -screen 0 640x480x24 -fbdir /dev/shm/yt &
  until [ -S /tmp/.X11-unix/X2 ]; do sleep .1; done
  DISPLAY=:2 PULSE_SERVER=unix:/proc/1/root$SOUND exec mpv --idle --force-window --vo=x11 --geometry=640x480+0+0 --no-border --osc=no \
    --script-opts=osc-idlescreen=no --input-ipc-server=/dev/shm/yt/mpv --ao=pulse,alsa --volume=100 --profile=fast --cache=yes \
    --demuxer-max-bytes=24M --demuxer-max-back-bytes=8M --osd-font-size=40 --no-terminal --log-file=/dev/shm/yt/mpv.log" &
python3 "$B/yt.py" "$B/arch/dev/shm/yt" chroot "$B/arch" /usr/bin/env -i HOME=/root PATH=/usr/bin /usr/bin/python3 /root/ythelp.py
stop
