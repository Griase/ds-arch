#!/bin/sh
# Runs inside Arch: downloads the newest yt-dlp from GitHub for the YouTube app.
set -e
curl -fL --retry 8 -o /root/yt-dlp.new https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp
mv /root/yt-dlp.new /root/yt-dlp
python3 /root/yt-dlp --version
