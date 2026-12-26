#!/usr/bin/env python3
"""Run on the Pi: make a ready-made driver account with their car, and print a one-time sign-in link.
The driver opens the link and types their name; that's all.
Usage: python3 ready-driver.py "Jacob" "Traxxas Stampede" --model "Traxxas Stampede" --board "Pit Brain v2" \\
          --firmware rmt-74 --battery "2S LiPo" --upgrades "LED lights, Gyro, Wheelie mode" [--force]
(data folder from GARAGE_DATA or the default below; refuses if a driver with that name exists unless --force)"""
import argparse, os, secrets, sqlite3, sys, time
ap = argparse.ArgumentParser()
ap.add_argument("name"); ap.add_argument("car")
for k in ("model", "board", "firmware", "battery", "upgrades"):
    ap.add_argument("--" + k, default="")
ap.add_argument("--url", default="https://stem-stillness-theatrics.ngrok-free.dev")
ap.add_argument("--force", action="store_true")
a = ap.parse_args()
DATA = os.environ.get("GARAGE_DATA", "/srv/storage/media/PitBrainGarage")
con = sqlite3.connect(os.path.join(DATA, "garage.db"))
if not a.force and con.execute("SELECT 1 FROM members WHERE lower(name)=lower(?)", (a.name,)).fetchone():
    sys.exit(f"A driver named {a.name} already exists. Use --force to make another.")
now = int(time.time())
cur = con.execute("INSERT INTO members(name,token,is_admin,created) VALUES(?,?,0,?)", (a.name, secrets.token_urlsafe(32), now))
mid = cur.lastrowid
con.execute("INSERT INTO cars(member_id,name,model,board,firmware,battery,upgrades,created) VALUES(?,?,?,?,?,?,?,?)",
            (mid, a.car, a.model, a.board, a.firmware, a.battery, a.upgrades, now))
admin = con.execute("SELECT id FROM members WHERE is_admin=1 ORDER BY id LIMIT 1").fetchone()
alpha = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
raw = "".join(secrets.choice(alpha) for _ in range(6)); code = raw[:3] + "-" + raw[3:]
con.execute("INSERT INTO invites(code,name,is_admin,created_by,created,member_id) VALUES(?,?,0,?,?,?)",
            (code, a.name, admin[0] if admin else None, now, mid))
con.commit()
print(f"{a.url}/join/{code}")
