#!/usr/bin/env python3
"""Fills an EMPTY folder with made-up drivers, so people can try a test copy without touching real accounts.

  python3 demo_data.py FOLDER     then start server.py with GARAGE_DATA=FOLDER
Prints two sign-in codes: one for the made-up admin, one for a brand-new driver. It never touches a folder that
already holds a Garage.
"""
import json
import math
import os
import random
import sys
import time

if len(sys.argv) != 2:
    sys.exit(__doc__)
folder = os.path.abspath(sys.argv[1])
if os.path.exists(os.path.join(folder, "garage.db")):
    sys.exit(f"{folder} already holds a Garage. Pick an empty folder.")
os.environ["GARAGE_DATA"] = folder
import server  # noqa: E402

server.print = lambda *a, **k: None   # its own first code is replaced below
server.setup()
os.remove(os.path.join(folder, "FIRST_INVITE.txt"))
con = server.db()
con.execute("DELETE FROM invites")
random.seed(7)
now = int(time.time())
DAY = 86400


def driver(name, home, bio, admin=0, founder=None):
    return con.execute("INSERT INTO members(name,token,is_admin,founder_no,created,last_seen,home,bio) VALUES(?,?,?,?,?,?,?,?)",
                       (name, server.secrets.token_urlsafe(32), admin, founder, now - 40 * DAY, now - 3600, home, bio)).lastrowid


def graph(sec):
    n = max(8, int(sec * 12))
    return json.dumps({"col": "pitch", "t": [round(i * sec * 1000 / n) for i in range(n + 1)],
                       "a": [round(max(0, 42 * math.sin(min(1, i / n * 4) * math.pi / 2) * (1 if i < n * .85 else (n - i) / (n * .15)) + random.uniform(-3, 3)), 1) for i in range(n + 1)]})


def car(mid, name, model, upgrades, wheelies, best):
    cid = con.execute("INSERT INTO cars(member_id,name,model,board,firmware,battery,upgrades,upload_key,last_sync,created) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (mid, name, model, "Pit Brain", "demo", "2S LiPo", upgrades, server.secrets.token_urlsafe(24), now - 5400, now - 38 * DAY)).lastrowid
    top = 0
    for i in range(wheelies):
        when = now - int((wheelies - i) * 24 * DAY / wheelies)
        v = round(best if i == wheelies - 3 else random.uniform(.6, best * .8), 1)
        sid = con.execute("INSERT INTO scores(car_id,member_id,kind,value,graph,created,ext_id,synced) VALUES(?,?,?,?,?,?,?,?)",
                          (cid, mid, "wheelie", v, graph(v), when, f"demo-w{i}", when)).lastrowid
        if v > top and i > 3:
            con.execute("INSERT INTO posts(member_id,car_id,kind,score_id,text,created) VALUES(?,?,?,?,?,?)", (mid, cid, "score", sid, "PB", when))
        top = max(top, v)
        if i % 4 == 0:
            con.execute("INSERT INTO scores(car_id,member_id,kind,value,created,ext_id,synced) VALUES(?,?,?,?,?,?,?)",
                        (cid, mid, "drive", random.randint(5, 24), when + 60, f"demo-ride-{i}", when))
    return cid


boss = driver("Pit Boss", "Wisconsin", "Made-up admin for the test copy.", admin=1)
ava = driver("Ava", "Maine", "Wheelies first, corners later.", founder=3)
ben = driver("Ben", "Ohio", "Trail truck and too many batteries.")
car(boss, "Shop Truck", "Short course 2WD", "LED lights, gyro", 34, 4.6)
a = car(ava, "Night Runner", "Monster truck 2WD", "underglow, metal gears", 46, 6.2)
b = car(ben, "Mudslinger", "Stadium truck", "new tires", 14, 2.9)
hi = con.execute("INSERT INTO posts(member_id,car_id,kind,text,created) VALUES(?,?,?,?,?)",
                 (ava, a, "build", "Underglow is finally in. Looks unreal after dark.", now - 7200)).lastrowid
con.execute("INSERT INTO posts(member_id,car_id,kind,text,created) VALUES(?,?,?,?,?)",
            (ben, b, "build", "New tires today. It hooks up way better on dirt.", now - 30000))
con.execute("INSERT INTO comments(post_id,member_id,text,created) VALUES(?,?,?,?)", (hi, ben, "Send a night video!", now - 5000))
con.execute("INSERT INTO likes VALUES(?,?)", (hi, ben))
con.execute("INSERT INTO messages(from_id,to_id,text,created) VALUES(?,?,?,?)", (ava, boss, "Hey, is there a race this weekend?", now - 4000))
con.execute("INSERT INTO help(member_id,car_id,note,created,kind,staff_unread) VALUES(?,?,?,?,?,1)",
            (ben, b, "My lights flicker when I punch the throttle. Any idea?", now - 9000, "setup"))
for mid in (boss, ava, ben):
    server.check_medals(con, mid)
con.execute("UPDATE posts SET created=? WHERE kind='medal'", (now - 2 * DAY,))
codes = []
for name, member in (("Pit Boss", boss), ("", None)):
    codes.append(server.make_code())
    con.execute("INSERT INTO invites(code,name,created,member_id) VALUES(?,?,?,?)", (codes[-1], name, now, member))
con.commit()
con.close()
print("Admin code (Pit Boss):", codes[0])
print("New driver code:      ", codes[1])
