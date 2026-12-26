#!/bin/sh
[ "$CLEAN" ] || exec env -i CLEAN=1 HOME=/root TERM=linux /bin/bash -lc "exec sh '$0'"
# Opens the Arch desktop on the DS's own screens.
B=$(cd "$(dirname "$0")" && pwd)
export XDG_RUNTIME_DIR=/var/run WAYLAND_DISPLAY=wayland-0 SDL_VIDEODRIVER=wayland SDL_TOUCH_MOUSE_EVENTS=0
exec >"$B/desk.log" 2>&1
echo "desk.sh up=$(cut -d" " -f1 /proc/uptime)"
swapon "$B/swap" 2>/dev/null &   # in the background: the desktop does not wait for it
# Sound for desktop apps: the DS's own PulseAudio, reached from inside Arch through /proc/1/root
SOUND=/tmp/pulse-socket; [ -S $SOUND ] || SOUND=$(find /run /tmp -maxdepth 3 -name native -type s | head -1)
echo "sound: $SOUND"
sh "$B/arch.sh" -c "
  rm -rf /tmp/.X1-lock /tmp/.X11-unix/X1 /dev/shm/fb; mkdir -p /dev/shm/fb
  # RANDR off: with it on, GTK sees a 1280x1024 monitor, so the desktop manager stretched wallpapers past the screen edge
  Xvfb :1 -screen 0 800x600x24 -dpi 110 -fbdir /dev/shm/fb -extension RANDR &
  until [ -S /tmp/.X11-unix/X1 ]; do sleep .1; done
  export DISPLAY=:1 PULSE_SERVER=unix:/proc/1/root$SOUND; exec dbus-run-session icewm-session" &
python3 "$B/desk.py" "$B/arch/dev/shm/fb/Xvfb_screen0" chroot "$B/arch" /usr/bin/env DISPLAY=:1 xdotool -
chroot "$B/arch" /usr/bin/pkill -f '^Xvfb :1 '
