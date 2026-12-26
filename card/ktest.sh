#!/bin/sh
# Test harness for our own kernel (release ends in -ds1). Does nothing on the stock kernel.
# Called from run.sh at boot. Writes what the kernel found to logs/ktest-*.log on this card, then
# restarts the DS (normal restart = back to the stock kernel) unless a file named KTEST_STAY is here.
B=$(cd "$(dirname "$0")" && pwd)
case "$(uname -r)" in *-ds1) ;; *) exit 0 ;; esac
mkdir -p "$B/logs"
L="$B/logs/ktest-$(date +%m%d-%H%M%S).log"
{
  echo "=== our kernel is running: $(uname -a)"
  echo "=== cmdline"; cat /proc/cmdline
  echo "=== uptime"; cat /proc/uptime
  echo "=== anbernic_misc"; ls /sys/class/anbernic_misc 2>&1 | tr '\n' ' '; echo
  for a in hallkey tpctrl chrg_dev lcdswap boot_device; do printf '%s=%s\n' $a "$(cat /sys/class/anbernic_misc/$a 2>&1)"; done
  echo "=== battery"; for p in /sys/class/power_supply/*; do echo "$p cap=$(cat $p/capacity 2>&1) status=$(cat $p/status 2>&1)"; done
  echo "=== input"; grep -E '^(N:|H:)' /proc/bus/input/devices
  echo "=== dri/mali/mpp"; ls -la /dev/dri /dev/mali0 /dev/mpp_service /dev/rga 2>&1 | head -12
  echo "=== modules"; cat /proc/modules
} >"$L" 2>&1
# Wi-Fi: the stock module was built for 6.1.141, so try to force it in if the stock scripts could not
if [ ! -d /sys/class/net/wlan0 ] && [ -f /lib/modules/RTL8821CS.ko ]; then
  echo "=== forcing RTL8821CS: $(insmod -f /lib/modules/RTL8821CS.ko 2>&1; echo exit=$?)" >>"$L"
  sleep 3
fi
{ echo "=== network"; ls /sys/class/net; ip -4 addr 2>&1 | head -12; } >>"$L" 2>&1
sleep 25
{ echo "=== dmesg"; dmesg; echo "=== later: uptime $(cut -d' ' -f1 /proc/uptime)"; echo "=== network"; ip -4 addr 2>&1 | head -12; } >>"$L" 2>&1
sync
[ -e "$B/KTEST_STAY" ] && exit 0
sleep 5
reboot
