#!/usr/bin/env python3
"""Run on the Pi to get a one-time code that signs an EXISTING driver in on a new phone/link.
Usage: python3 add-device-code.py "Matt"   (data folder from GARAGE_DATA or the default below)"""
import os, sqlite3, sys, time, secrets
DATA = os.environ.get("GARAGE_DATA", "/srv/storage/media/PitBrainGarage")
name = sys.argv[1] if len(sys.argv) > 1 else "Matt"
con = sqlite3.connect(os.path.join(DATA, "garage.db"))
row = con.execute("SELECT id, is_admin FROM members WHERE name=? ORDER BY is_admin DESC, id LIMIT 1", (name,)).fetchone()
if not row:
    sys.exit(f"No driver named {name}")
a = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
raw = "".join(secrets.choice(a) for _ in range(6)); code = raw[:3] + "-" + raw[3:]
con.execute("INSERT INTO invites(code,name,is_admin,created_by,created,member_id) VALUES(?,?,?,?,?,?)",
            (code, name, row[1], row[0], int(time.time()), row[0]))
con.commit()
print(code)
