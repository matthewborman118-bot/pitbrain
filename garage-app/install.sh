#!/bin/bash
# Pit Brain Garage - installer for Matt's Pi "networkpi". Runs as the normal user, NO sudo.
#   ./install.sh check     -> read-only checks, changes nothing
#   ./install.sh install   -> installs (only after Matt's OK)
# Rules (from Matt's handoff): data only in ONE new folder on the "Media" drive (found by UUID),
# never format/repair/chmod/chown the drive, keep >= 10 GB free, private (Tailscale/LAN) only,
# don't disturb the dashboard (8765), Pi-hole, Kodi, Samba or Tailscale.
set -euo pipefail
MODE="${1:-check}"
UUID=2ae4d373-6377-4d5c-b12b-107fd7a91986
MNT=/srv/storage/media
DATA="$MNT/PitBrainGarage"
APP="$HOME/pit-garage"
PORT="${GARAGE_PORT:-8090}"
SRC="$(cd "$(dirname "$0")" && pwd)"

echo "== 1. Media drive =="
REAL_MNT=$(findmnt -rno TARGET -S "UUID=$UUID" || true)
if [ "$REAL_MNT" != "$MNT" ]; then
  echo "STOP: drive UUID $UUID is not mounted at $MNT (found: '${REAL_MNT:-not mounted}')."; exit 1
fi
findmnt "$MNT"
FREE=$(df -B1 --output=avail "$MNT" | tail -1)
echo "Free: $((FREE/1000000000)) GB"
[ "$FREE" -gt 20000000000 ] || { echo "STOP: less than 20 GB free on Media."; exit 1; }

echo "== 2. Folder on the drive =="
if [ -d "$DATA" ]; then echo "$DATA already exists"; ls -la "$DATA" | head
elif [ -w "$MNT" ]; then echo "OK: $MNT is writable by $(whoami); will create $DATA"
else echo "STOP: $(whoami) can't create a folder in $MNT (no sudo allowed). Matt needs to make $DATA owned by $(whoami)."; exit 1; fi

echo "== 3. Port $PORT =="
if ss -ltn | awk '{print $4}' | grep -qE "[:.]$PORT\$"; then echo "STOP: port $PORT is in use"; ss -ltnp 2>/dev/null | grep ":$PORT " || true; exit 1; fi
echo "Port $PORT is free"

echo "== 4. System =="
python3 --version
free -m | sed -n '1,2p'
echo "Linger (user services start at boot): $(loginctl show-user "$(whoami)" -p Linger --value 2>/dev/null || echo unknown)"
systemctl --user --no-pager list-units --type=service --state=running 2>/dev/null | grep -E "dashboard|garage" || true

if [ "$MODE" != install ]; then echo; echo "CHECK DONE - nothing was changed."; exit 0; fi

echo "== 5. Install =="
mkdir -p "$DATA" "$APP"
cp "$SRC/server.py" "$SRC/mailer.py" "$SRC/backup.py" "$SRC/push.py" "$APP/"
rm -rf "$APP/static"; cp -r "$SRC/static" "$APP/static"
( cd "$SRC" && sha256sum server.py mailer.py backup.py push.py static/* ) > /tmp/garage-src.sha
( cd "$APP" && sha256sum -c /tmp/garage-src.sha --quiet ) && echo "Copy verified"
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/pit-garage.service" <<UNIT
[Unit]
Description=Pit Brain Garage test app
After=network-online.target

[Service]
Environment=GARAGE_DATA=$DATA
Environment=GARAGE_REQUIRE_MOUNT=$MNT
Environment=GARAGE_REQUIRE_UUID=$UUID
Environment=GARAGE_PORT=$PORT
ExecStart=/usr/bin/python3 $APP/server.py
Restart=on-failure
RestartSec=20
MemoryMax=120M
Nice=10

[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now pit-garage
sleep 3
systemctl --user --no-pager --lines=8 status pit-garage || true
curl -fsS "http://127.0.0.1:$PORT/api/me" && echo && echo "Garage is answering."
echo "Dashboard still up: $(curl -s -o /dev/null -w '%{http_code}' http://192.168.12.162:8765/)"
echo "Home Wi-Fi link:  http://192.168.12.162:$PORT"
echo "Tailscale link:   http://100.82.37.74:$PORT"
[ -f "$DATA/FIRST_INVITE.txt" ] && echo "Matt's first sign-in code: $(cat "$DATA/FIRST_INVITE.txt")"
