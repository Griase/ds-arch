#!/bin/sh
# Run once on the DS: installs the desktop and its apps into Arch (and 1 GB of spare memory on the card).
B=$(cd "$(dirname "$0")" && pwd)
sh "$B/arch.sh" -c '
  pacman -Syu --noconfirm --needed xorg-server-xvfb xorg-xrdb xdotool icewm dbus ttf-dejavu || exit 1
  for p in pcmanfm lxterminal mousepad netsurf elementary-icon-theme htop viewnior galculator xarchiver evince python-gobject; do
    pacman -S --noconfirm --needed $p || bad="$bad $p"; done
  rm -f /var/cache/pacman/pkg/*; echo "Skipped: ${bad:-nothing}"' || { echo "INSTALL FAILED: send me the lines above"; exit 1; }
if [ ! -f "$B/swap" ]; then  # spare memory on the card, so big apps do not crash the DS
  dd if=/dev/zero of="$B/swap" bs=1M count=1024 && chmod 600 "$B/swap" && mkswap "$B/swap"; fi
sync; echo "DONE: run  sh $B/run.sh desk"
