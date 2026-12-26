#!/bin/sh
# Installs what the YouTube app needs. Run again to update it.
B=$(cd "$(dirname "$0")" && pwd)
sh "$B/arch.sh" -c '
  sed -i "s/^ParallelDownloads.*/ParallelDownloads = 2/" /etc/pacman.conf
  n=0; until pacman -Syu --noconfirm --needed mpv python nodejs; do
    n=$((n+1)); [ $n = 8 ] && exit 1; echo "--- try $n failed, trying again"; sleep 10; done
  curl -fL --retry 8 -o /root/yt-dlp https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp || exit 1
  sed -i "s#^import json, sys\$#import json, sys; sys.path.insert(0, \"/root/yt-dlp\")#" /root/ythelp.py
  rm -f /var/cache/pacman/pkg/*' || { echo "INSTALL FAILED: send me the lines above"; exit 1; }
sync; echo "DONE: run  sh $B/run.sh yt"
