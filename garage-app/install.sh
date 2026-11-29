#!/bin/bash
# Pit Brain Garage - installer for a Raspberry Pi.
# Run from this folder:   sudo ./install.sh
# What it does:
#   1. Finds the USB drive and makes sure it mounts at /mnt/garage-usb on every boot
#      (it never formats or erases anything).
#   2. Copies the app to /opt/pit-garage.
#   3. Starts it as a background service on port 8080 that restarts by itself.
set -euo pipefail
PORT="${GARAGE_PORT:-8080}"
MNT=/mnt/garage-usb
APP=/opt/pit-garage
RUN_USER="${SUDO_USER:-pi}"
[ "$(id -u)" = 0 ] || { echo "Run with sudo: sudo ./install.sh"; exit 1; }
command -v python3 >/dev/null || { echo "python3 missing: sudo apt install python3"; exit 1; }

echo "== USB drives on this Pi =="
lsblk -o NAME,TRAN,SIZE,FSTYPE,LABEL,UUID,MOUNTPOINT | sed -n '1p;/usb\|sd[a-z][0-9]/p'

if mountpoint -q "$MNT"; then
  echo "USB already mounted at $MNT"
else
  PART="${GARAGE_USB_PART:-}"
  if [ -z "$PART" ]; then
    DISK=$(lsblk -dno NAME,TRAN | awk '$2=="usb"{print $1; exit}')
    [ -n "$DISK" ] || { echo "No USB drive found. Plug it in and run again."; exit 1; }
    PART=$(lsblk -lno NAME,FSTYPE "/dev/$DISK" | awk '$2!=""{print $1}' | tail -n1)
    [ -n "$PART" ] || { echo "The USB drive has no readable partition. Stop here and ask in the Garage thread."; exit 1; }
  fi
  UUID=$(blkid -s UUID -o value "/dev/$PART")
  FSTYPE=$(blkid -s TYPE -o value "/dev/$PART")
  echo "Using /dev/$PART ($FSTYPE, UUID $UUID)"
  # If the desktop auto-mounted it somewhere else, unmount that first.
  for m in $(lsblk -no MOUNTPOINT "/dev/$PART"); do umount "$m" || true; done
  mkdir -p "$MNT"
  RUID=$(id -u "$RUN_USER"); RGID=$(id -g "$RUN_USER")
  case "$FSTYPE" in
    vfat|exfat|ntfs|ntfs3) OPTS="defaults,nofail,uid=$RUID,gid=$RGID,umask=022,x-systemd.device-timeout=15s" ;;
    *) OPTS="defaults,nofail,x-systemd.device-timeout=15s" ;;
  esac
  [ "$FSTYPE" = ntfs ] && FSTYPE=ntfs3
  if ! grep -q "$UUID" /etc/fstab; then
    cp /etc/fstab "/etc/fstab.backup-$(date +%Y%m%d%H%M%S)"
    echo "UUID=$UUID $MNT $FSTYPE $OPTS 0 0" >> /etc/fstab
    echo "Added the USB drive to /etc/fstab (backup saved next to it)."
  fi
  systemctl daemon-reload
  mount "$MNT"
fi
mkdir -p "$MNT/garage-data"
chown "$RUN_USER": "$MNT/garage-data" 2>/dev/null || true

echo "== Copying app to $APP =="
mkdir -p "$APP"
cp -r server.py static "$APP/"

cat > /etc/systemd/system/pit-garage.service <<UNIT
[Unit]
Description=Pit Brain Garage test app
After=network-online.target local-fs.target
RequiresMountsFor=$MNT

[Service]
User=$RUN_USER
Environment=GARAGE_DATA=$MNT/garage-data
Environment=GARAGE_REQUIRE_MOUNT=$MNT
Environment=GARAGE_PORT=$PORT
ExecStart=/usr/bin/python3 $APP/server.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now pit-garage
sleep 2
systemctl --no-pager --lines=5 status pit-garage || true
IP=$(hostname -I | awk '{print $1}')
echo
echo "== Done =="
echo "Open on a phone on your home Wi-Fi:  http://$IP:$PORT"
if [ -f "$MNT/garage-data/FIRST_INVITE.txt" ]; then
  echo "Matt's first sign-in code: $(cat "$MNT/garage-data/FIRST_INVITE.txt")"
fi
