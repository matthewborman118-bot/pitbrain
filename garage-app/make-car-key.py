#!/usr/bin/env python3
"""Run on the Pi: make (or replace) the auto-sync key for one car, by driver + car name.
Usage: GARAGE_DATA=/srv/storage/media/PitBrainGarage python3 make-car-key.py Matt "Old Green"
Prints only the key. Keep it private (it lets a car/laptop add runs to that car)."""
import os, secrets, sqlite3, sys
DATA = os.environ.get("GARAGE_DATA", "/srv/storage/media/PitBrainGarage")
driver, car = sys.argv[1], sys.argv[2]
con = sqlite3.connect(os.path.join(DATA, "garage.db"))
cols = [r[1] for r in con.execute("PRAGMA table_info(cars)")]
if "upload_key" not in cols:
    sys.exit("Update and restart the Garage first (no upload_key column yet).")
rows = con.execute("""SELECT c.id FROM cars c JOIN members m ON m.id=c.member_id
                      WHERE m.name=? AND c.name=?""", (driver, car)).fetchall()
if len(rows) != 1:
    sys.exit(f"Found {len(rows)} cars named {car!r} for {driver!r}; need exactly 1.")
key = secrets.token_urlsafe(24)
con.execute("UPDATE cars SET upload_key=? WHERE id=?", (key, rows[0][0]))
con.commit()
print(key)
