#!/bin/sh
# Puts this folder's files on the DS. Run ON THE DS from the folder you copied (or:  ssh ds 'sh /path/install.sh').
#   sh install.sh           copy the scripts, the Arch config and the Apps buttons (old files are saved in backup/)
#   sh install.sh boot      also start the desktop at power-on, before the DS menu (undo: sh install.sh noboot)
#   sh install.sh noboot    put the DS boot files back the way they were
# Needs the Arch card ("arch" partition) with the arch/ folder, and the packages from card/setup.sh.
H=$(cd "$(dirname "$0")" && pwd); B=/tmp/card
mkdir -p $B; grep -q " $B " /proc/mounts || mount -L arch $B || mount /dev/mmcblk2p2 $B || { echo "Can't find the Arch card"; exit 1; }
[ -d $B/arch/usr ] || { echo "No Arch folder in $B"; exit 1; }
AUTOSTART=/mnt/mod/ctrl/autostart; LINE='[ -x /mnt/mod/ctrl/archdesk.sh ] && /mnt/mod/ctrl/archdesk.sh'

case "$1" in
noboot)
  [ -f $AUTOSTART.orig ] && cp $AUTOSTART.orig $AUTOSTART && echo "autostart restored"
  rm -f /mnt/mod/ctrl/archdesk.sh /etc/init.d/S55arch; echo "The DS starts its own menu again."; exit 0 ;;
esac

BAK=$B/backup/install-$(date +%Y%m%d-%H%M%S); mkdir -p $BAK
for f in $H/card/*; do n=$(basename $f); [ -f $B/$n ] && cp -p $B/$n $BAK/; cp $f $B/$n; done
chmod +x $B/*.sh
( cd $H/chroot && find . -type f ) | while read -r f; do
  d=$B/arch/$f; case "$f" in */Choices) [ -f "$d" ] && continue;; esac   # keep the browser settings you changed
  mkdir -p "$(dirname "$d")"; cp "$H/chroot/$f" "$d"; done
chmod +x $B/arch/usr/local/bin/*; chmod +x $B/arch/root/.icewm/startup
cp $H/store/dsapps.py $B/arch/usr/local/bin/dsapps; chmod +x $B/arch/usr/local/bin/dsapps
cp $H/store/catalog.json $B/arch/usr/local/share/dsapps/catalog.json
mkdir -p /mnt/sdcard/Roms/APPS; cp $H/apps/*.sh /mnt/sdcard/Roms/APPS/
echo "Files installed. Old ones are in $BAK"

if [ "$1" = boot ]; then
  [ -f $AUTOSTART.orig ] || cp -p $AUTOSTART $AUTOSTART.orig          # saved once, never overwritten
  cp $H/system/archdesk.sh /mnt/mod/ctrl/archdesk.sh; chmod 755 /mnt/mod/ctrl/archdesk.sh
  cp $H/system/S55arch /etc/init.d/S55arch; chmod 755 /etc/init.d/S55arch      # new file: nothing of the DS is replaced
  grep -qF "$LINE" $AUTOSTART || sed -i "\$ s|^exit 0\$|$LINE\nexit 0|" $AUTOSTART
  grep -qF "$LINE" $AUTOSTART && echo "Boot hook installed: the DS now starts the desktop first. Skip it once by putting a file named NO_DESK on the SD card." || echo "Could not add the boot line"
fi
