#!/bin/sh
# Runs one DS app in the foreground and returns when it closes:  sh run.sh desk|term|yt
# Used at boot (before the DS menu starts) and by the Apps buttons, so both start the same way.
B=$(cd "$(dirname "$0")" && pwd)
app=${1:-desk}
[ -f "$B/$app.sh" ] || exit 1

# One app at a time: two desktops fight over the same X server and both die
pgrep -f "$B/(desk|term|yt)\.py" >/dev/null && exit 0

# Our own kernel: log what it found and go back to the stock one (does nothing on the stock kernel)
[ -f "$B/ktest.sh" ] && sh "$B/ktest.sh" &

# The menu switches the touch panel off (tpctrl=1) when it starts an app: switch it back on
echo 0 >/sys/class/anbernic_misc/tpctrl 2>/dev/null

# loadapp.sh turns networking off before the menu and the menu turns it back on: do the same
nmcli networking on >/dev/null 2>&1 &

# Keep the last run's log, so a crash can still be read afterwards
mkdir -p "$B/logs"; cp "$B/$app.log" "$B/logs/$app.prev.log" 2>/dev/null
START=$(date +%s)
sh "$B/$app.sh" &
P=$!
# Watchdog: if the app never opens its window, give the DS back to the menu
i=0
while ! pgrep -f "$B/$app\.py" >/dev/null; do
  kill -0 $P 2>/dev/null || exit 0
  i=$((i + 1)); [ $i -ge 90 ] && { kill $P; exit 0; }
  sleep 1
done
wait $P; CODE=$?
# Anything that ends within 20 seconds, or with an error, goes in logs/crash.log together with the end of its log
if [ $CODE -ne 0 ] || [ $(( $(date +%s) - START )) -lt 20 ]; then
  { echo "=== $(date '+%F %T') $app exited with $CODE after $(( $(date +%s) - START ))s"; tail -15 "$B/$app.log"; dmesg | grep -i -E 'out of memory|oom|killed process|segfault|panic|call trace' | tail -5; } >>"$B/logs/crash.log" 2>&1
fi
exit 0
