#!/bin/sh
[ "$CLEAN" ] || exec env -i CLEAN=1 HOME=/root TERM=linux /bin/bash -lc "exec sh '$0'"
# Opens Arch on the DS's own screens.
D=$(cd "$(dirname "$0")" && pwd)
export XDG_RUNTIME_DIR=/var/run WAYLAND_DISPLAY=wayland-0 SDL_VIDEODRIVER=wayland SDL_TOUCH_MOUSE_EVENTS=0
exec python3 "$D/term.py" "$@" >"$D/term.log" 2>&1
