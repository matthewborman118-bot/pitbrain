#!/bin/sh
# Install the Garage auto-sync timer on the race laptop (2026-11-29). Runs garage_push.py
# every 5 minutes as the race user. Separate from the race dashboard; touches nothing else.
# Needs ~/smart-ecx/garage.json (see garage_push.py) - not in git.
set -eu
cp "$(dirname "$0")/garage_push.py" /home/race/smart-ecx/garage_push.py
mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/garage-push.service <<'UNIT'
[Unit]
Description=Send saved ECX wheelies to the Pit Brain Garage

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -u /home/race/smart-ecx/garage_push.py
UNIT
cat > ~/.config/systemd/user/garage-push.timer <<'UNIT'
[Unit]
Description=Send saved ECX wheelies to the Pit Brain Garage every 5 minutes

[Timer]
OnBootSec=3min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now garage-push.timer
systemctl --user is-active garage-push.timer
