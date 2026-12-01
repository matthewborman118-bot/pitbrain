#!/usr/bin/env python3
"""Pit Brain Garage - small test server for a Raspberry Pi.

Only uses the Python standard library (no pip installs).
All data (database, photos, logs, backups) lives in GARAGE_DATA,
which should be a folder on the USB drive.

Run:  GARAGE_DATA=/mnt/garage-usb/garage-data python3 server.py
"""
import calendar
import json
import os
import re
import secrets
import shutil
import sqlite3
import sys
import threading
import time
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
DATA = os.environ.get("GARAGE_DATA", os.path.join(HERE, "data"))
PORT = int(os.environ.get("GARAGE_PORT", "8080"))
HOST = os.environ.get("GARAGE_HOST", "0.0.0.0")

# ---- storage caps (from the approved Pit Crew plan) ----
MAX_BODY = 1_600_000            # biggest request we accept
MAX_PHOTO = 450_000             # phone shrinks photos to ~300 KB before upload
PHOTOS_PER_CAR = 20
MAX_LOG = 512_000               # one wheelie / ride log file
LOG_DAYS = 90                   # raw logs deleted after this
FREE_HISTORY_DAYS = 7           # (not enforced while testing: everyone is Pit Crew)
MIN_FREE_DISK = int(os.environ.get("GARAGE_MIN_FREE", 12_000_000_000))  # drive must keep >= ~10 GB free
MAX_GARAGE_BYTES = int(os.environ.get("GARAGE_MAX_BYTES", 5_000_000_000))  # whole Garage folder cap
MAX_CARS = 6
MAX_TEXT = 500
MAX_MESSAGE = 1000

KINDS = {
    "wheelie": {"label": "Longest wheelie", "unit": "s", "max": 120},
    "jump": {"label": "Biggest jump", "unit": "s air", "max": 10},
    "drive": {"label": "Drive time", "unit": "min", "max": 600},
}

# Camera-track laps from Matt's race laptop: shown on the car's public Track tab only. Never on the feed,
# leaderboards, medals or challenges, since other drivers don't have the camera setup.
TRACK = {"label": "Track time", "unit": "min", "max": 600}
DB_PATH = os.path.join(DATA, "garage.db")
PHOTO_DIR = os.path.join(DATA, "photos")
LOG_DIR = os.path.join(DATA, "logs")
BACKUP_DIR = os.path.join(DATA, "backups")

SCHEMA = """
CREATE TABLE IF NOT EXISTS members(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, token TEXT UNIQUE NOT NULL,
  is_admin INTEGER DEFAULT 0, founder_no INTEGER, created INTEGER);
CREATE TABLE IF NOT EXISTS invites(
  code TEXT PRIMARY KEY, name TEXT, is_admin INTEGER DEFAULT 0,
  created_by INTEGER, used_by INTEGER, created INTEGER, member_id INTEGER);
CREATE TABLE IF NOT EXISTS cars(
  id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL, name TEXT NOT NULL,
  model TEXT DEFAULT '', board TEXT DEFAULT '', firmware TEXT DEFAULT '',
  battery TEXT DEFAULT '', upgrades TEXT DEFAULT '', photo_id INTEGER, created INTEGER);
CREATE TABLE IF NOT EXISTS photos(
  id INTEGER PRIMARY KEY, member_id INTEGER, car_id INTEGER, file TEXT,
  bytes INTEGER, created INTEGER);
CREATE TABLE IF NOT EXISTS scores(
  id INTEGER PRIMARY KEY, car_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
  kind TEXT NOT NULL, value REAL NOT NULL, note TEXT DEFAULT '',
  graph TEXT, log_file TEXT, log_name TEXT, created INTEGER);
CREATE TABLE IF NOT EXISTS posts(
  id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL, car_id INTEGER,
  kind TEXT NOT NULL, score_id INTEGER, text TEXT DEFAULT '',
  photo_id INTEGER, link TEXT DEFAULT '', created INTEGER);
CREATE TABLE IF NOT EXISTS likes(post_id INTEGER, member_id INTEGER,
  PRIMARY KEY(post_id, member_id));
CREATE TABLE IF NOT EXISTS comments(
  id INTEGER PRIMARY KEY, post_id INTEGER, member_id INTEGER, text TEXT, created INTEGER);
CREATE TABLE IF NOT EXISTS help(
  id INTEGER PRIMARY KEY, member_id INTEGER, car_id INTEGER, note TEXT,
  log_file TEXT, log_name TEXT, status TEXT DEFAULT 'open', created INTEGER);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY, from_id INTEGER NOT NULL, to_id INTEGER NOT NULL,
  text TEXT NOT NULL, created INTEGER, read_at INTEGER);
CREATE TABLE IF NOT EXISTS medals(
  id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL, medal_id TEXT NOT NULL,
  period TEXT NOT NULL DEFAULT '', detail TEXT DEFAULT '', earned INTEGER, given_by INTEGER,
  UNIQUE(member_id, medal_id, period));
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX IF NOT EXISTS messages_pair ON messages(to_id, from_id, id);
CREATE INDEX IF NOT EXISTS scores_kind ON scores(kind, value);
CREATE INDEX IF NOT EXISTS posts_created ON posts(created);
"""


FEED_SQL = """
    SELECT p.*, m.name driver, m.founder_no, c.name car, c.model car_model, c.photo_id car_photo,
           s.kind score_kind, s.value score_value, s.note score_note, s.graph, s.ext_id IS NOT NULL AS from_car,
           (SELECT COUNT(*) FROM likes l WHERE l.post_id=p.id) likes,
           (SELECT COUNT(*) FROM likes l WHERE l.post_id=p.id AND l.member_id=?) liked,
           (SELECT COUNT(*) FROM comments x WHERE x.post_id=p.id) n_comments
    FROM posts p JOIN members m ON m.id=p.member_id
    LEFT JOIN cars c ON c.id=p.car_id LEFT JOIN scores s ON s.id=p.score_id
    WHERE COALESCE(s.kind, '') != 'drive' {where} ORDER BY p.created DESC, p.id DESC LIMIT {limit}"""


def feed_rows(con, me_id, where="", args=(), limit=30):
    where = re.sub(r"^\s*WHERE\b", "AND", where)  # FEED_SQL already has a WHERE
    feed = rows(con.execute(FEED_SQL.format(where=where, limit=int(limit)), [me_id] + list(args)))
    for f in feed:
        f["graph"] = json.loads(f["graph"]) if f["graph"] else None
        f["mine"] = f["member_id"] == me_id
    return feed


# ---- medals (the pictures live in static/medals.js) ----
# auto: checked whenever a car sends a run. weekly_champ: checked hourly. The rest are given by an admin.
MEDAL_IDS = ["first_lift", "five_sec", "ten_sec", "century", "road_warrior", "crown", "big_air",
             "weekly_champ", "challenge", "pit_crew", "founder", "champion"]
GIVEN_MEDALS = ["challenge", "pit_crew", "founder", "champion", "weekly_champ"]
REPEATABLE = {"weekly_champ", "challenge", "champion"}
TZ_OFFSET = int(os.environ.get("GARAGE_TZ_OFFSET", -6 * 3600))  # weeks run Monday-Sunday, Matt's time


def member_progress(con, mid):
    r = con.execute("""SELECT
        COALESCE(SUM(kind='wheelie'), 0) wheelies, MAX(CASE WHEN kind='wheelie' THEN value END) best_wheelie,
        COALESCE(SUM(CASE WHEN kind='drive' THEN value END), 0) drive_min,
        MAX(CASE WHEN kind='jump' THEN value END) best_jump
        FROM scores WHERE member_id=?""", (mid,)).fetchone()
    return dict(r)


# ---- status LEDs on the Pi (leds/pit_leds.py reads /api/leds once a second) ----
LED_EVENTS = {"upload": 0, "record": 0, "test": 0}   # last time each happened (memory only)
LED_DEFAULTS = {"on": True, "brightness": 40, "night": False, "night_from": "22:00", "night_to": "07:00"}


def led_settings(con):
    r = con.execute("SELECT value FROM settings WHERE key='leds'").fetchone()
    out = dict(LED_DEFAULTS)
    if r:
        try:
            out.update({k: v for k, v in json.loads(r["value"]).items() if k in LED_DEFAULTS})
        except ValueError:
            pass
    return out


def _read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def _active(unit, user=True):
    import subprocess
    try:
        r = subprocess.run(["systemctl"] + (["--user"] if user else []) + ["is-active", unit],
                           capture_output=True, text=True, timeout=4)
        return r.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def pi_info():
    """Read-only Pi health for Matt's controls (no sudo, nothing written)."""
    import subprocess
    out = {"host": os.uname().nodename}
    t = _read("/sys/class/thermal/thermal_zone0/temp")
    out["temp_c"] = round(int(t) / 1000, 1) if t.isdigit() else None
    thr = _read("/sys/devices/platform/soc/soc:firmware/get_throttled")
    if not thr:
        try:
            thr = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=4).stdout.split("=")[-1].strip()
        except Exception:
            thr = ""
    try:
        v = int(thr, 16)
        out["power"] = {"raw": hex(v), "low_now": bool(v & 1), "throttled_now": bool(v & 6), "hot_now": bool(v & 8),
                        "low_since_boot": bool(v & 0x10000), "throttled_since_boot": bool(v & 0x60000)}
    except ValueError:
        out["power"] = None
    try:
        out["load"] = float(_read("/proc/loadavg").split()[0])
    except (ValueError, IndexError):
        out["load"] = None
    mem = {}
    for line in _read("/proc/meminfo").splitlines():
        k, _, rest = line.partition(":")
        if k in ("MemTotal", "MemAvailable"):
            mem[k] = int(rest.split()[0]) * 1024
    out["mem_total"], out["mem_free"] = mem.get("MemTotal"), mem.get("MemAvailable")
    try:
        out["uptime"] = int(float(_read("/proc/uptime").split()[0]))
    except (ValueError, IndexError):
        out["uptime"] = None
    disks = []
    for label, path in (("SD card", "/"), ("Media drive", DATA)):
        try:
            u = shutil.disk_usage(path)
            disks.append({"name": label, "free": u.free, "total": u.total})
        except OSError:
            disks.append({"name": label, "free": None, "total": None})
    out["disks"] = disks
    out["services"] = [{"name": n, "state": _active(u, user)} for n, u, user in (
        ("Garage", "pit-garage", True), ("Public link (ngrok)", "pit-garage-ngrok", True),
        ("Status lights", "pit-leds", True), ("Pi-hole", "pihole-FTL", False))]
    return out


def give_medal(con, mid, medal_id, detail="", period="", quiet=False, given_by=None, when=None):
    """Adds the medal if this driver doesn't have it yet (for this period). Returns True if new."""
    cur = con.execute("INSERT OR IGNORE INTO medals(member_id,medal_id,period,detail,earned,given_by) VALUES(?,?,?,?,?,?)",
                      (mid, medal_id, period, detail, when or now(), given_by))
    if cur.rowcount and not quiet:
        LED_EVENTS["record"] = now()
        con.execute("INSERT INTO posts(member_id,kind,text,link,created) VALUES(?,?,?,?,?)",
                    (mid, "medal", medal_id, detail[:200], when or now()))
    return bool(cur.rowcount)


def check_medals(con, mid, quiet=False):
    p = member_progress(con, mid)
    bw, n, dm, bj = p["best_wheelie"] or 0, p["wheelies"], p["drive_min"], p["best_jump"] or 0
    if n >= 1:
        give_medal(con, mid, "first_lift", "First wheelie sent by the car", quiet=quiet)
    if bw >= 5:
        give_medal(con, mid, "five_sec", f"Held a {bw:.1f} s wheelie", quiet=quiet)
    if bw >= 10:
        give_medal(con, mid, "ten_sec", f"Held a {bw:.1f} s wheelie", quiet=quiet)
    if n >= 100:
        give_medal(con, mid, "century", f"{n} wheelies sent by the car", quiet=quiet)
    if dm >= 600:
        give_medal(con, mid, "road_warrior", f"{dm / 60:.1f} hours driven", quiet=quiet)
    if bj >= 1:
        give_medal(con, mid, "big_air", f"{bj:.1f} s of air", quiet=quiet)
    for k in ("wheelie", "jump"):  # holds 1st place all time
        r = con.execute("SELECT member_id, value FROM scores WHERE kind=? ORDER BY value DESC, created LIMIT 1", (k,)).fetchone()
        if r and r["member_id"] == mid:
            what = "longest wheelie" if k == "wheelie" else "biggest jump"
            give_medal(con, mid, "crown", f"1st place · {what} {r['value']:.1f} s", quiet=quiet)
    check_challenges(con, mid, quiet=quiet)
    m = con.execute("SELECT founder_no FROM members WHERE id=?", (mid,)).fetchone()
    if m and m["founder_no"]:
        give_medal(con, mid, "founder", f"Founder #{m['founder_no']:03d}", quiet=quiet)


# ---- automatic monthly challenges: 3 a month, picked from this list in rotation ----
CHALLENGES = [
    {"id": "wheelie_30", "title": "Wheelie Marathon", "goal": 30, "unit": "wheelies", "how": "Send 30 wheelies this month."},
    {"id": "drive_120", "title": "Seat Time", "goal": 120, "unit": "min", "how": "Drive 2 hours this month."},
    {"id": "long_3s_5", "title": "Hang Time", "goal": 5, "unit": "wheelies of 3 s+", "how": "Hold 5 wheelies of 3 seconds or longer."},
    {"id": "days_8", "title": "Every Day Driver", "goal": 8, "unit": "days", "how": "Drive on 8 different days."},
    {"id": "beat_pb", "title": "Beat Yourself", "goal": 1, "unit": "new best", "how": "Beat your own best wheelie from before this month."},
    {"id": "sessions_10", "title": "Ten Sessions", "goal": 10, "unit": "sessions", "how": "Do 10 drive sessions this month."},
    {"id": "long_5s_1", "title": "Five Second Hold", "goal": 1, "unit": "wheelie of 5 s+", "how": "Hold one wheelie of 5 seconds or longer."},
    {"id": "wheelie_60", "title": "Sixty Lifts", "goal": 60, "unit": "wheelies", "how": "Send 60 wheelies this month."},
    {"id": "drive_300", "title": "Long Haul", "goal": 300, "unit": "min", "how": "Drive 5 hours this month."},
]


def month_window(t):
    lt = time.gmtime(t + TZ_OFFSET)
    start = calendar.timegm((lt.tm_year, lt.tm_mon, 1, 0, 0, 0)) - TZ_OFFSET
    ny, nm = (lt.tm_year + 1, 1) if lt.tm_mon == 12 else (lt.tm_year, lt.tm_mon + 1)
    end = calendar.timegm((ny, nm, 1, 0, 0, 0)) - TZ_OFFSET
    return start, end, lt.tm_year * 12 + lt.tm_mon - 1, time.strftime("%B %Y", lt)


def month_challenges(t=None):
    start, end, idx, label = month_window(t or now())
    picks = [CHALLENGES[(idx * 3 + i) % len(CHALLENGES)] for i in range(3)]
    return start, end, label, picks


def challenge_progress(con, mid, t=None):
    start, end, label, picks = month_challenges(t)
    q = lambda sql, *a: con.execute(sql, (mid, start, end) + a).fetchone()[0] or 0
    out = []
    for c in picks:
        i = c["id"]
        if i.startswith("wheelie_"):
            v = q("SELECT COUNT(*) FROM scores WHERE member_id=? AND created>=? AND created<? AND kind='wheelie'")
        elif i.startswith("drive_"):
            v = q("SELECT SUM(value) FROM scores WHERE member_id=? AND created>=? AND created<? AND kind='drive'")
        elif i.startswith("long_"):
            secs = 3 if i == "long_3s_5" else 5
            v = q("SELECT COUNT(*) FROM scores WHERE member_id=? AND created>=? AND created<? AND kind='wheelie' AND value>=?", secs)
        elif i == "days_8":
            v = q(f"SELECT COUNT(DISTINCT (created + {TZ_OFFSET}) / 86400) FROM scores WHERE member_id=? AND created>=? AND created<?")
        elif i == "sessions_10":
            v = q("SELECT COUNT(*) FROM scores WHERE member_id=? AND created>=? AND created<? AND kind='drive'")
        elif i == "beat_pb":
            before = con.execute("SELECT MAX(value) FROM scores WHERE member_id=? AND kind='wheelie' AND created<?", (mid, start)).fetchone()[0]
            best = q("SELECT MAX(value) FROM scores WHERE member_id=? AND created>=? AND created<? AND kind='wheelie'")
            v = 1 if before is not None and best > before else 0
        else:
            v = 0
        out.append(dict(c, value=round(v, 1), done=v >= c["goal"], period=f"{start}-{i}"))
    return {"month": label, "ends": end, "challenges": out}


def check_challenges(con, mid, quiet=False):
    d = challenge_progress(con, mid)
    for c in d["challenges"]:
        if c["done"]:
            give_medal(con, mid, "challenge", f"{c['title']} · {d['month']}", period=c["period"], quiet=quiet)


def week_start(t):
    local_day = (t + TZ_OFFSET) // 86400
    monday = local_day - ((local_day + 3) % 7)  # 1970-01-01 was a Thursday
    return monday * 86400 - TZ_OFFSET


def check_weekly(con):
    """After each week ends, the #1 driver on each board gets Weekly Champion (everyone is Pit Crew while testing)."""
    end = week_start(now())
    start = end - 7 * 86400
    label = time.strftime("%b %-d", time.gmtime(start + TZ_OFFSET))
    for k in KINDS:
        agg = "SUM" if k == "drive" else "MAX"
        r = con.execute(f"""SELECT member_id, {agg}(value) v FROM scores WHERE kind=? AND created>=? AND created<?
                            GROUP BY member_id ORDER BY v DESC LIMIT 1""", (k, start, end)).fetchone()
        if r:
            val = f"{r['v'] / 60:.1f} h" if k == "drive" and r["v"] >= 60 else (f"{r['v']:.0f} min" if k == "drive" else f"{r['v']:.1f} s")
            give_medal(con, r["member_id"], "weekly_champ", f"Week of {label} · {KINDS[k]['label'].lower()} {val}",
                       period=f"{start}-{k}", when=end)


def make_ready_account(con, name, car):
    """A driver account made by an admin before the driver signs in, with their car filled in.
    Their sign-in link opens it, and the name they type replaces this one."""
    cur = con.execute("INSERT INTO members(name,token,is_admin,created) VALUES(?,?,0,?)",
                      (clean(name, 30) or "Driver", secrets.token_urlsafe(32), now()))
    mid = cur.lastrowid
    con.execute("INSERT INTO cars(member_id,name,model,board,firmware,battery,upgrades,created) VALUES(?,?,?,?,?,?,?,?)",
                (mid, clean(car.get("name"), 60), clean(car.get("model"), 60), clean(car.get("board"), 60),
                 clean(car.get("firmware"), 60), clean(car.get("battery"), 60), clean(car.get("upgrades"), 200), now()))
    return mid


def unread_count(con, me_id):
    return con.execute("SELECT COUNT(*) FROM messages WHERE to_id=? AND read_at IS NULL", (me_id,)).fetchone()[0]


def now():
    return int(time.time())


def db():
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def make_code():
    alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    raw = "".join(secrets.choice(alphabet) for _ in range(6))
    return raw[:3] + "-" + raw[3:]


def setup():
    for d in (DATA, PHOTO_DIR, LOG_DIR, BACKUP_DIR):
        os.makedirs(d, exist_ok=True)
    con = db()
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    # add columns that newer versions need to an older database
    for table, col, typ in (("invites", "member_id", "INTEGER"), ("cars", "upload_key", "TEXT"),
                            ("scores", "ext_id", "TEXT"), ("scores", "synced", "INTEGER"),
                            ("members", "last_seen", "INTEGER"), ("members", "bio", "TEXT"),
                            ("members", "home", "TEXT"), ("cars", "info_synced", "INTEGER"),
                            ("cars", "last_sync", "INTEGER")):
        cols = [r[1] for r in con.execute(f"PRAGMA table_info({table})")]
        if col not in cols:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS scores_ext ON scores(car_id, ext_id)")
    old = [r[0] for r in con.execute("SELECT id FROM scores WHERE kind='drive' AND ext_id LIKE '%-drive-%'")]
    if old:  # laptop lap sessions sent as "drive" before 11-30 -> "track"
        marks = ",".join("?" * len(old))
        con.execute(f"DELETE FROM likes WHERE post_id IN (SELECT id FROM posts WHERE score_id IN ({marks}))", old)
        con.execute(f"DELETE FROM comments WHERE post_id IN (SELECT id FROM posts WHERE score_id IN ({marks}))", old)
        con.execute(f"DELETE FROM posts WHERE score_id IN ({marks})", old)
        con.execute(f"UPDATE scores SET kind='track' WHERE id IN ({marks})", old)
    for (mid,) in con.execute("SELECT id FROM members").fetchall():
        check_medals(con, mid, quiet=True)  # medals already earned before medals existed: no feed flood
    has_members = con.execute("SELECT COUNT(*) FROM members").fetchone()[0]
    has_admin_invite = con.execute(
        "SELECT code FROM invites WHERE is_admin=1 AND used_by IS NULL").fetchone()
    if not has_members:
        code = has_admin_invite["code"] if has_admin_invite else make_code()
        if not has_admin_invite:
            con.execute("INSERT INTO invites(code,name,is_admin,created) VALUES(?,?,1,?)",
                        (code, "Matt", now()))
        con.commit()
        with open(os.path.join(DATA, "FIRST_INVITE.txt"), "w") as f:
            f.write(code + "\n")
        print(f"*** First sign-in code (admin): {code}", flush=True)
    con.commit()
    con.close()


def disk_free():
    try:
        return shutil.disk_usage(DATA).free
    except OSError:
        return 0


_size_cache = [0, 0]


def garage_bytes():
    # re-measure at most every 10 minutes (walking the folder is slow on a Pi 3)
    if time.time() - _size_cache[0] > 600:
        _size_cache[:] = [time.time(), folder_bytes(DATA)]
    return _size_cache[1]


def folder_bytes(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


# ---------------- log parsing (wheelie CSV from the car page) ----------------
ANGLE_HINTS = ("pitch", "nose", "angle", "deg", "p0")
TIME_HINTS = ("t_ms", "ms", "time", "t")


def graph_from_log(text):
    """Best effort: find a nose-angle column and return up to 120 points."""
    lines = [l for l in text.splitlines() if l.strip() and not l.startswith("#")]
    if len(lines) < 3:
        return None
    sep = "," if lines[0].count(",") >= lines[0].count("\t") else "\t"
    header = [h.strip().lower() for h in lines[0].split(sep)]
    ai = ti = None
    for hint in ANGLE_HINTS:
        for i, h in enumerate(header):
            if hint in h and ai is None:
                ai = i
        if ai is not None:
            break
    for hint in TIME_HINTS:
        for i, h in enumerate(header):
            if (h == hint or h.startswith(hint)) and ti is None and i != ai:
                ti = i
        if ti is not None:
            break
    if ai is None:
        return None
    pts = []
    for l in lines[1:]:
        parts = l.split(sep)
        try:
            a = float(parts[ai])
            t = float(parts[ti]) if ti is not None else len(pts)
        except (ValueError, IndexError):
            continue
        pts.append((t, a))
    if len(pts) < 3:
        return None
    step = max(1, len(pts) // 120)
    pts = pts[::step][:120]
    t0 = pts[0][0]
    return {"col": header[ai], "t": [round(p[0] - t0, 1) for p in pts],
            "a": [round(p[1], 1) for p in pts]}


def save_log(prefix, text):
    name = f"{prefix}-{now()}-{secrets.token_hex(4)}.txt"
    with open(os.path.join(LOG_DIR, name), "w", encoding="utf-8") as f:
        f.write(text)
    return name


# ---------------- cleanup + backups (runs in background) ----------------
def housekeeping():
    while True:
        try:
            cutoff = now() - LOG_DAYS * 86400
            con = db()
            for r in con.execute("SELECT id, log_file FROM scores WHERE log_file IS NOT NULL AND created < ?", (cutoff,)):
                try:
                    os.remove(os.path.join(LOG_DIR, r["log_file"]))
                except OSError:
                    pass
                con.execute("UPDATE scores SET log_file=NULL WHERE id=?", (r["id"],))
            check_weekly(con)
            con.commit()
            # nightly database backup, keep the last 7
            stamp = time.strftime("%Y-%m-%d")
            target = os.path.join(BACKUP_DIR, f"garage-{stamp}.db")
            if not os.path.exists(target):
                dst = sqlite3.connect(target)
                con.backup(dst)
                dst.close()
                olds = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("garage-"))
                for f in olds[:-7]:
                    os.remove(os.path.join(BACKUP_DIR, f))
            con.close()
        except Exception as e:  # never let cleanup kill the server
            print("housekeeping error:", e, flush=True)
        time.sleep(3600)


# ---------------- HTTP ----------------
class ApiError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status = status
        self.msg = msg


MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".png": "image/png", ".svg": "image/svg+xml",
        ".json": "application/json", ".webmanifest": "application/manifest+json",
        ".jpg": "image/jpeg", ".ico": "image/x-icon"}

_join_tries = {}

# ---- Matt's Pi files page (dashboard on :8765) through the Garage, admin sign-in only ----
FILES_PREFIX = "/pi-files"
FILES_PORT = int(os.environ.get("PI_FILES_PORT", "8765"))
# the files page listens on the Pi's home address (not 127.0.0.1), so try both
FILES_HOSTS = os.environ.get("PI_FILES_HOSTS", "127.0.0.1,192.168.12.162").split(",")
_HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers",
        "transfer-encoding", "upgrade", "host", "content-length"}
_URL_ATTR = re.compile(rb'''((?:href|src|action|poster|data-src)\s*=\s*["'])/(?!/|pi-files/)''', re.I)
_URL_CSS = re.compile(rb'''url\((["']?)/(?!/|pi-files/)''', re.I)
# fetch / XHR / form posts that build "/something" in JavaScript get the prefix too
_PATCH = (b"<script>(function(){var P='" + FILES_PREFIX.encode() + b"';function f(u){return (typeof u==='string'&&u[0]==='/'&&u[1]!=='/'&&u.indexOf(P+'/')!==0&&u!==P)?P+u:u}"
          b"var F=window.fetch;window.fetch=function(u,o){return F.call(this,typeof u==='string'?f(u):u,o)};"
          b"var O=XMLHttpRequest.prototype.open;XMLHttpRequest.prototype.open=function(m,u){arguments[1]=f(u);return O.apply(this,arguments)};"
          b"var A=window.location.assign.bind(window.location);window.location.assign=function(u){A(f(u))};"
          b"var E=window.EventSource;if(E){window.EventSource=function(u,o){return new E(f(u),o)}}})();</script>")
_BAR = (b'<div style="position:sticky;top:0;z-index:99999;background:#151a17;color:#eef2ee;font:600 14px system-ui;'
        b'padding:8px 12px;display:flex;gap:12px;align-items:center"><a href="/#me" style="color:#ff8a4c;text-decoration:none">'
        b'&larr; Garage</a><span style="opacity:.7">networkpi files (only you can see this)</span></div>')


def clean(s, n=MAX_TEXT):
    s = str(s or "").strip()
    return s[:n]


class Handler(BaseHTTPRequestHandler):
    server_version = "PitBrainGarage/1"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    # ---- helpers ----
    def send_json(self, obj, status=200, extra_headers=None):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path, ctype, cache="no-cache"):
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            return self.send_json({"error": "Not found"}, 404)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            raise ApiError(413, "That file is too big.")
        return self.rfile.read(n) if n else b""

    def json_body(self):
        raw = self.body()
        try:
            return json.loads(raw or b"{}")
        except ValueError:
            raise ApiError(400, "Bad request")

    def me(self, con, required=True):
        c = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        tok = c["garage"].value if "garage" in c else ""
        m = None
        if tok:
            m = con.execute("SELECT * FROM members WHERE token=?", (tok,)).fetchone()
        if required and not m:
            raise ApiError(401, "Please sign in with your code.")
        return dict(m) if m else None

    def own_car(self, con, me, car_id):
        car = con.execute("SELECT * FROM cars WHERE id=?", (car_id,)).fetchone()
        if not car or (car["member_id"] != me["id"] and not me["is_admin"]):
            raise ApiError(403, "That's not your car.")
        return dict(car)

    def need_space(self):
        if disk_free() < MIN_FREE_DISK or garage_bytes() > MAX_GARAGE_BYTES:
            raise ApiError(507, "The garage drive is almost full. Tell Matt.")

    # ---- routing ----
    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_DELETE(self):
        self.route("DELETE")

    def do_PUT(self):
        self.route("PUT")

    def do_HEAD(self):
        self.route("HEAD")

    def pi_files(self, method):
        """Passes the request to the Pi's own files page. Only Matt (admin) gets through."""
        import http.client
        con = db()
        try:
            me = self.me(con, required=False)
        finally:
            con.close()
        if not me or not me["is_admin"]:
            raise ApiError(404, "Not found")   # don't even admit it exists
        rest = self.path[len(FILES_PREFIX):] or "/"
        if not rest.startswith("/"):
            rest = "/" + rest
        hdrs = {}
        for k, v in self.headers.items():
            if k.lower() in _HOP or k.lower().startswith("x-forwarded") or k.lower() == "accept-encoding":
                continue
            if k.lower() == "cookie":   # never hand the Garage sign-in to the other app
                v = "; ".join(c for c in v.split(";") if not c.strip().startswith("garage="))
                if not v.strip():
                    continue
            if k.lower() in ("origin", "referer"):
                v = re.sub(r"^https?://[^/]+(/pi-files)?", "http://{HOST}:%d" % FILES_PORT, v)
            hdrs[k] = v
        n = int(self.headers.get("Content-Length") or 0)
        try:
            up = None
            for host in FILES_HOSTS:
                try:
                    up = http.client.HTTPConnection(host.strip(), FILES_PORT, timeout=60)
                    up.connect()
                    break
                except OSError:
                    up = None
            if up is None:
                raise OSError("no files page")
            hdrs = {k: v.replace("{HOST}", up.host) for k, v in hdrs.items()}
            hdrs["Host"] = f"{up.host}:{FILES_PORT}"
            up.putrequest(method, rest, skip_host=True, skip_accept_encoding=True)
            for k, v in hdrs.items():
                up.putheader(k, v)
            if n or method in ("POST", "PUT"):
                up.putheader("Content-Length", str(n))
            up.endheaders()
            left = n
            while left > 0:   # stream uploads in pieces (no big file in memory)
                chunk = self.rfile.read(min(65536, left))
                if not chunk:
                    break
                up.send(chunk)
                left -= len(chunk)
            r = up.getresponse()
        except OSError:
            raise ApiError(502, "The Pi's files page isn't answering (port %d)." % FILES_PORT)
        ctype = r.getheader("Content-Type", "")
        html = "text/html" in ctype
        self.send_response(r.status)
        for k, v in r.getheaders():
            kl = k.lower()
            if kl in _HOP or (html and kl == "content-length"):
                continue
            if kl == "location" and v.startswith("/") and not v.startswith("//"):
                v = FILES_PREFIX + v
            elif kl == "location":
                v = re.sub(rf"^https?://(127\.0\.0\.1|localhost|192\.168\.12\.162):{FILES_PORT}", FILES_PREFIX, v)
            if kl == "set-cookie":
                v = re.sub(r"(?i)path=/(?!pi-files)", "Path=" + FILES_PREFIX + "/", v)
            self.send_header(k, v)
        self.send_header("X-Robots-Tag", "noindex")
        self.send_header("Cache-Control", "private, no-store")
        if html:
            data = r.read(8_000_000)
            data = _URL_CSS.sub(rb"url(\1" + FILES_PREFIX.encode() + b"/", _URL_ATTR.sub(rb"\1" + FILES_PREFIX.encode() + b"/", data))
            m = re.search(rb"<head[^>]*>", data, re.I)
            data = data[:m.end()] + _PATCH + data[m.end():] if m else _PATCH + data
            m = re.search(rb"<body[^>]*>", data, re.I)
            if m:
                data = data[:m.end()] + _BAR + data[m.end():]
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(data)
        else:
            self.end_headers()
            if method != "HEAD":
                while True:   # stream downloads / videos (Range requests pass straight through)
                    chunk = r.read(65536)
                    if not chunk:
                        break
                    try:
                        self.wfile.write(chunk)
                    except OSError:
                        break
        up.close()

    def route(self, method):
        u = urlparse(self.path)
        path = u.path
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if path == FILES_PREFIX or path.startswith(FILES_PREFIX + "/"):
                return self.pi_files(method)
            if path.startswith("/api/"):
                con = db()
                try:
                    return self.api(method, path[4:], q, con)
                finally:
                    con.close()
            if method != "GET":
                raise ApiError(405, "No")
            m = re.fullmatch(r"/photos/(\d+)\.jpg", path)
            if m:
                return self.photo(int(m.group(1)))
            if path in ("/", "/index.html") or path.startswith("/join/"):
                return self.send_file(os.path.join(STATIC, "index.html"), MIME[".html"])
            name = path.lstrip("/")
            if re.fullmatch(r"[a-z0-9_\-]+\.[a-z]+", name or "-"):
                ext = os.path.splitext(name)[1]
                full = os.path.join(STATIC, name)
                if ext in MIME and os.path.isfile(full):
                    return self.send_file(full, MIME[ext])
            raise ApiError(404, "Not found")
        except ApiError as e:
            self.send_json({"error": e.msg}, e.status)
        except Exception as e:
            print("error:", repr(e), flush=True)
            self.send_json({"error": "Something broke on the garage server."}, 500)

    def photo(self, pid):
        con = db()
        try:
            self.me(con)
            r = con.execute("SELECT file FROM photos WHERE id=?", (pid,)).fetchone()
        finally:
            con.close()
        if not r:
            raise ApiError(404, "Not found")
        self.send_file(os.path.join(PHOTO_DIR, r["file"]), "image/jpeg", "private, max-age=86400")

    # ---- API ----
    def api(self, method, p, q, con):
        # --- sign in ---
        if p == "/join" and method == "POST":
            ip = self.client_address[0]
            tries = [t for t in _join_tries.get(ip, []) if t > now() - 600]
            if len(tries) >= 10:
                raise ApiError(429, "Too many tries. Wait 10 minutes.")
            _join_tries[ip] = tries + [now()]
            b = self.json_body()
            code = clean(b.get("code"), 12).upper().replace(" ", "")
            if len(code) == 6:
                code = code[:3] + "-" + code[3:]
            inv = con.execute("SELECT * FROM invites WHERE code=? AND used_by IS NULL", (code,)).fetchone()
            if not inv:
                raise ApiError(400, "That code didn't work. Check it with Matt.")
            if inv["member_id"]:  # a code to sign an existing (or ready-made) driver in on another phone/link
                old = con.execute("SELECT token, last_seen FROM members WHERE id=?", (inv["member_id"],)).fetchone()
                if not old:
                    raise ApiError(400, "That code didn't work. Check it with Matt.")
                tok = old["token"]
                name = clean(b.get("name"), 30)
                if name and not old["last_seen"]:  # ready-made account: first sign-in sets the name they type
                    con.execute("UPDATE members SET name=? WHERE id=?", (name, inv["member_id"]))
                con.execute("UPDATE invites SET used_by=? WHERE code=?", (inv["member_id"], code))
            else:
                name = clean(b.get("name") or inv["name"], 30) or "Driver"
                tok = secrets.token_urlsafe(32)
                cur = con.execute("INSERT INTO members(name,token,is_admin,created) VALUES(?,?,?,?)",
                                  (name, tok, inv["is_admin"], now()))
                con.execute("UPDATE invites SET used_by=? WHERE code=?", (cur.lastrowid, code))
            con.commit()
            ck = f"garage={tok}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax"
            if self.headers.get("X-Forwarded-Proto") == "https":
                ck += "; Secure"
            return self.send_json({"ok": True}, 200, {"Set-Cookie": ck})

        # --- board, firmware and battery, read from the car itself by the race laptop ---
        if p == "/car-info" and method == "POST":
            key = self.headers.get("X-Car-Key", "")
            car = con.execute("SELECT * FROM cars WHERE upload_key=?", (key,)).fetchone() if len(key) >= 20 else None
            if not car:
                raise ApiError(403, "Unknown car key")
            b = self.json_body()
            vals = {k: clean(b.get(k), 60) for k in ("board", "firmware", "battery")}
            con.execute("UPDATE cars SET board=COALESCE(NULLIF(?,''),board), firmware=COALESCE(NULLIF(?,''),firmware),"
                        " battery=COALESCE(NULLIF(?,''),battery), info_synced=?, last_sync=? WHERE id=?",
                        (vals["board"], vals["firmware"], vals["battery"], now(), now(), car["id"]))
            con.commit()
            return self.send_json({"ok": True})

        # --- runs sent automatically by a car / the race laptop (no phone needed) ---
        if p == "/car-upload" and method == "POST":
            key = self.headers.get("X-Car-Key", "")
            car = con.execute("SELECT * FROM cars WHERE upload_key=?", (key,)).fetchone() if len(key) >= 20 else None
            if not car:
                raise ApiError(403, "Unknown car key")
            self.need_space()
            b = self.json_body()
            kind = b.get("kind")
            ext = clean(b.get("run_id"), 60)
            if not ext:
                raise ApiError(400, "run_id needed")
            if kind == "drive" and "-drive-" in ext:
                kind = "track"  # the race laptop's camera lap sessions
            if kind not in KINDS and kind != "track":
                raise ApiError(400, "Unknown kind")
            con.execute("UPDATE cars SET last_sync=? WHERE id=?", (now(), car["id"]))
            con.commit()
            if con.execute("SELECT 1 FROM scores WHERE car_id=? AND ext_id=?", (car["id"], ext)).fetchone():
                return self.send_json({"ok": True, "duplicate": True})
            try:
                value = round(float(b.get("value")), 2)
            except (TypeError, ValueError):
                raise ApiError(400, "Bad value")
            if not (0 < value <= (KINDS.get(kind) or TRACK)["max"]):
                raise ApiError(400, "Value out of range")
            when = int(b.get("when") or now())
            when = min(max(when, now() - 400 * 86400), now())
            log_text = b.get("log_text") or ""
            graph = log_file = None
            if log_text:
                if len(log_text.encode()) > MAX_LOG:
                    raise ApiError(413, "Log too big")
                graph = graph_from_log(log_text)
                if when > now() - LOG_DAYS * 86400:
                    log_file = save_log(f"score-{car['id']}", log_text)
            prev = con.execute("SELECT MAX(value) FROM scores WHERE car_id=? AND kind=?", (car["id"], kind)).fetchone()[0]
            top_before = con.execute("SELECT MAX(value) FROM scores WHERE kind=?", (kind,)).fetchone()[0]
            cur = con.execute("INSERT INTO scores(car_id,member_id,kind,value,note,graph,log_file,log_name,created,ext_id,synced) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                              (car["id"], car["member_id"], kind, value, clean(b.get("note"), 200),
                               json.dumps(graph) if graph else None, log_file, ext, when, ext, now()))
            LED_EVENTS["upload"] = now()
            if kind == "track":  # public on the car's Track tab only: no highlights, feed, medals
                con.commit()
                return self.send_json({"ok": True, "id": cur.lastrowid})
            pb = prev is None or value > prev
            n = con.execute("SELECT COUNT(*) FROM scores WHERE car_id=? AND kind=?", (car["id"], kind)).fetchone()[0]
            # Highlight label: took 1st place > personal best > milestone (10th, 25th, 50th... run)
            if top_before is not None and value > top_before and kind != "drive":
                tag = "TOP"
            elif pb:
                tag = "PB"
            elif n in (10, 25, 50, 100, 250, 500, 1000):
                tag = f"M{n}"
            else:
                tag = ""
            # feed: only highlights (1st place, personal best, milestones), one card per drive session,
            # and jumps. Ordinary wheelies stay on the car page so the feed isn't 20 look-alike cards.
            # Drive sessions never go on the feed (Matt 12-01): they stay on the car's own page.
            if not b.get("quiet") and kind != "drive" and (tag or kind == "jump"):
                con.execute("INSERT INTO posts(member_id,car_id,kind,score_id,text,created) VALUES(?,?,?,?,?,?)",
                            (car["member_id"], car["id"], "score", cur.lastrowid, tag, when))
            if tag in ("TOP", "PB") and kind != "drive" and not b.get("quiet"):
                LED_EVENTS["record"] = now()
            check_medals(con, car["member_id"], quiet=bool(b.get("quiet")))
            con.commit()
            return self.send_json({"ok": True, "id": cur.lastrowid, "personal_best": pb})

        if p == "/leds" and method == "GET":
            # for the LED helper on this Pi only (ngrok visitors arrive with X-Forwarded-For)
            if self.client_address[0] != "127.0.0.1" or self.headers.get("X-Forwarded-For"):
                raise ApiError(404, "Not found")
            con.execute("SELECT 1 FROM members LIMIT 1")  # drive/database broken -> 500 -> red LED
            free = disk_free()
            return self.send_json({"settings": led_settings(con), "events": LED_EVENTS, "now": now(),
                                   "disk": "low" if free < MIN_FREE_DISK + 3_000_000_000 else "ok"})

        me = self.me(con, required=(p != "/me"))
        if p == "/me":
            if not me:
                return self.send_json({"signed_in": False, "kinds": KINDS})
            cars = rows(con.execute("SELECT * FROM cars WHERE member_id=? ORDER BY id", (me["id"],)))
            since = me.get("last_seen") or 0
            synced = rows(con.execute("""SELECT c.name car, COUNT(*) n, MAX(s.value) best FROM scores s
                JOIN cars c ON c.id=s.car_id WHERE c.member_id=? AND s.synced>=? GROUP BY c.id""", (me["id"], since)))
            con.execute("UPDATE members SET last_seen=? WHERE id=?", (now(), me["id"]))
            con.commit()
            return self.send_json({"signed_in": True, "id": me["id"], "name": me["name"],
                                   "is_admin": bool(me["is_admin"]), "founder_no": me["founder_no"],
                                   "cars": cars, "kinds": KINDS, "synced": synced if since else [],
                                   "bio": me.get("bio") or "", "home": me.get("home") or "",
                                   "unread": unread_count(con, me["id"]),
                                   "new_medals": rows(con.execute(
                                       "SELECT medal_id, detail, earned FROM medals WHERE member_id=? AND earned>=? ORDER BY earned",
                                       (me["id"], since))) if since else []})

        if p == "/medals" and method == "GET":
            mid = int(q.get("member") or me["id"])
            have = rows(con.execute("SELECT medal_id, detail, earned, period FROM medals WHERE member_id=? ORDER BY earned DESC", (mid,)))
            owners = {r["medal_id"]: r["n"] for r in con.execute("SELECT medal_id, COUNT(DISTINCT member_id) n FROM medals GROUP BY medal_id")}
            drivers = con.execute("SELECT COUNT(*) FROM members").fetchone()[0]
            return self.send_json({"have": have, "owners": owners, "drivers": drivers,
                                   "progress": member_progress(con, mid) if mid == me["id"] else None,
                                   "challenges": challenge_progress(con, mid) if mid == me["id"] else None,
                                   "is_me": mid == me["id"]})

        if p == "/unread":
            return self.send_json({"unread": unread_count(con, me["id"])})

        # --- profiles ---
        if p == "/profile" and method == "POST":
            b = self.json_body()
            name = clean(b.get("name"), 30)
            if not name:
                raise ApiError(400, "Your name can't be empty.")
            con.execute("UPDATE members SET name=?, bio=?, home=? WHERE id=?",
                        (name, clean(b.get("bio"), 300), clean(b.get("home"), 40), me["id"]))
            con.commit()
            return self.send_json({"ok": True})

        if p == "/members" and method == "GET":
            return self.send_json({"members": rows(con.execute(
                """SELECT m.id, m.name, m.founder_no, m.home,
                          (SELECT COUNT(*) FROM cars c WHERE c.member_id=m.id) n_cars
                   FROM members m ORDER BY m.name COLLATE NOCASE"""))})

        m = re.fullmatch(r"/members/(\d+)", p)
        if m and method == "GET":
            mid = int(m.group(1))
            mem = con.execute("SELECT id,name,founder_no,is_admin,created,bio,home,last_seen FROM members WHERE id=?", (mid,)).fetchone()
            if not mem:
                raise ApiError(404, "No such driver")
            cars = rows(con.execute(
                """SELECT c.id, c.name, c.model, c.photo_id, c.upload_key IS NOT NULL AS auto_sync,
                          (SELECT MAX(value) FROM scores s WHERE s.car_id=c.id AND s.kind='wheelie') best_wheelie,
                          (SELECT COUNT(*) FROM scores s WHERE s.car_id=c.id AND s.kind!='track') runs
                   FROM cars c WHERE c.member_id=? ORDER BY c.id""", (mid,)))
            tot = con.execute(
                """SELECT COUNT(*) runs,
                          MAX(CASE WHEN kind='wheelie' THEN value END) best_wheelie,
                          SUM(CASE WHEN kind='wheelie' THEN 1 ELSE 0 END) wheelies,
                          COALESCE(SUM(CASE WHEN kind='drive' THEN value END), 0) drive_min
                   FROM scores WHERE member_id=? AND kind!='track'""", (mid,)).fetchone()
            firsts = 0
            for k in KINDS:
                agg = "SUM" if k == "drive" else "MAX"
                r = con.execute(f"""SELECT member_id FROM scores WHERE kind=? GROUP BY car_id
                                    ORDER BY {agg}(value) DESC LIMIT 1""", (k,)).fetchone()
                if r and r["member_id"] == mid:
                    firsts += 1
            out = dict(mem)
            out["online"] = bool(mem["last_seen"] and mem["last_seen"] > now() - 600)
            out.pop("last_seen")
            out["medals"] = rows(con.execute("SELECT medal_id, detail, earned FROM medals WHERE member_id=? ORDER BY earned DESC", (mid,)))
            return self.send_json({"member": out, "cars": cars, "totals": dict(tot, firsts=firsts),
                                   "posts": feed_rows(con, me["id"], "WHERE p.member_id=?", [mid], 15),
                                   "is_me": mid == me["id"]})

        # --- private messages between drivers ---
        if p == "/messages" and method == "GET":
            convs = rows(con.execute(
                """SELECT o.id, o.name, o.founder_no, x.text, x.created, x.from_id,
                          (SELECT COUNT(*) FROM messages u WHERE u.to_id=? AND u.from_id=o.id AND u.read_at IS NULL) unread
                   FROM (SELECT CASE WHEN from_id=? THEN to_id ELSE from_id END other, MAX(id) last_id
                         FROM messages WHERE from_id=? OR to_id=? GROUP BY other) t
                   JOIN messages x ON x.id=t.last_id JOIN members o ON o.id=t.other
                   ORDER BY x.id DESC""", (me["id"],) * 4))
            return self.send_json({"conversations": convs, "me": me["id"]})

        m = re.fullmatch(r"/messages/(\d+)", p)
        if m:
            other = con.execute("SELECT id,name,founder_no,last_seen FROM members WHERE id=?", (int(m.group(1)),)).fetchone()
            if not other:
                raise ApiError(404, "No such driver")
            oid = other["id"]
            if method == "POST":
                if oid == me["id"]:
                    raise ApiError(400, "That's you.")
                text = clean(self.json_body().get("text"), MAX_MESSAGE)
                if not text:
                    raise ApiError(400, "Type a message first.")
                cur = con.execute("INSERT INTO messages(from_id,to_id,text,created) VALUES(?,?,?,?)",
                                  (me["id"], oid, text, now()))
                con.commit()
                return self.send_json({"ok": True, "id": cur.lastrowid})
            if method == "GET":
                after = int(q.get("after") or 0)
                msgs = rows(con.execute(
                    """SELECT * FROM (SELECT id, from_id, text, created, read_at FROM messages
                       WHERE ((from_id=? AND to_id=?) OR (from_id=? AND to_id=?)) AND id>?
                       ORDER BY id DESC LIMIT 200) ORDER BY id""", (me["id"], oid, oid, me["id"], after)))
                con.execute("UPDATE messages SET read_at=? WHERE to_id=? AND from_id=? AND read_at IS NULL",
                            (now(), me["id"], oid))
                con.commit()
                return self.send_json({"with": {"id": oid, "name": other["name"], "founder_no": other["founder_no"],
                                                "online": bool(other["last_seen"] and other["last_seen"] > now() - 600)},
                                       "messages": msgs, "me": me["id"]})

        m = re.fullmatch(r"/cars/(\d+)/key", p)
        if m and method == "POST":
            car = self.own_car(con, me, int(m.group(1)))
            key = secrets.token_urlsafe(24)
            con.execute("UPDATE cars SET upload_key=? WHERE id=?", (key, car["id"]))
            con.commit()
            return self.send_json({"ok": True, "key": key})

        if p == "/device-code" and method == "POST":
            code = make_code()
            con.execute("DELETE FROM invites WHERE member_id=? AND used_by IS NULL", (me["id"],))
            con.execute("INSERT INTO invites(code,name,is_admin,created_by,created,member_id) VALUES(?,?,?,?,?,?)",
                        (code, me["name"], me["is_admin"], me["id"], now(), me["id"]))
            con.commit()
            return self.send_json({"ok": True, "code": code})

        if p == "/signout" and method == "POST":
            return self.send_json({"ok": True}, 200, {"Set-Cookie": "garage=; Path=/; Max-Age=0"})

        # --- cars ---
        if p == "/cars" and method == "POST":
            b = self.json_body()
            car_id = b.get("id")
            fields = {k: clean(b.get(k), 60) for k in ("name", "model", "board", "firmware", "battery")}
            fields["upgrades"] = clean(b.get("upgrades"), 200)
            if not fields["name"]:
                raise ApiError(400, "Give your car a name.")
            if car_id:
                self.own_car(con, me, car_id)
                # board / firmware / battery come from the car itself now; the form only sends name, model, upgrades
                con.execute("UPDATE cars SET name=?,model=?,upgrades=? WHERE id=?",
                            (fields["name"], fields["model"], fields["upgrades"], car_id))
            else:
                n = con.execute("SELECT COUNT(*) FROM cars WHERE member_id=?", (me["id"],)).fetchone()[0]
                if n >= MAX_CARS:
                    raise ApiError(400, f"Up to {MAX_CARS} cars for now.")
                cur = con.execute("INSERT INTO cars(member_id,name,model,board,firmware,battery,upgrades,created) VALUES(?,?,?,?,?,?,?,?)",
                                  (me["id"], *fields.values(), now()))
                car_id = cur.lastrowid
            con.commit()
            return self.send_json({"ok": True, "id": car_id})

        m = re.fullmatch(r"/cars/(\d+)", p)
        if m and method == "GET":
            cid = int(m.group(1))
            car = con.execute("SELECT c.*, m.name AS owner, m.founder_no AS owner_founder FROM cars c JOIN members m ON m.id=c.member_id WHERE c.id=?", (cid,)).fetchone()
            if not car:
                raise ApiError(404, "No such car")
            best = {}
            for k in KINDS:
                r = con.execute("SELECT MAX(value) v, COUNT(*) n, COALESCE(SUM(value), 0) t FROM scores WHERE car_id=? AND kind=?", (cid, k)).fetchone()
                best[k] = {"best": r["v"], "count": r["n"], "total": r["t"]}
            photos = rows(con.execute("SELECT id FROM photos WHERE car_id=? ORDER BY id DESC", (cid,)))
            recent = rows(con.execute("SELECT id,kind,value,note,created,graph IS NOT NULL AS has_graph FROM scores WHERE car_id=? AND kind!='track' ORDER BY created DESC, id DESC LIMIT 20", (cid,)))
            track = rows(con.execute("SELECT id,value,note,created FROM scores WHERE car_id=? AND kind='track' ORDER BY created DESC LIMIT 60", (cid,)))
            car = dict(car)
            car["auto_sync"] = bool(car.pop("upload_key", None))
            # total drive time = driving sessions + camera-track sessions (all real time on the car)
            t = con.execute("SELECT COALESCE(SUM(value), 0), MAX(synced) FROM scores WHERE car_id=? AND kind IN ('drive','track')",
                            (cid,)).fetchone()
            car["drive_total"] = t[0]
            car["last_sync"] = max((x for x in (car.get("last_sync"), car.get("info_synced"), t[1]) if x), default=None)
            return self.send_json({"car": car, "best": best, "photos": photos, "recent": recent, "track": track,
                                   "mine": car["member_id"] == me["id"]})

        if m and method == "DELETE":
            cid = int(m.group(1))
            self.own_car(con, me, cid)
            for r in con.execute("SELECT file FROM photos WHERE car_id=?", (cid,)):
                try:
                    os.remove(os.path.join(PHOTO_DIR, r["file"]))
                except OSError:
                    pass
            for r in con.execute("SELECT log_file FROM scores WHERE car_id=? AND log_file IS NOT NULL", (cid,)):
                try:
                    os.remove(os.path.join(LOG_DIR, r["log_file"]))
                except OSError:
                    pass
            con.execute("DELETE FROM likes WHERE post_id IN (SELECT id FROM posts WHERE car_id=?)", (cid,))
            con.execute("DELETE FROM comments WHERE post_id IN (SELECT id FROM posts WHERE car_id=?)", (cid,))
            for t in ("posts", "scores", "photos"):
                con.execute(f"DELETE FROM {t} WHERE car_id=?", (cid,))
            con.execute("DELETE FROM cars WHERE id=?", (cid,))
            con.commit()
            return self.send_json({"ok": True})

        # --- photos (raw JPEG body, already shrunk by the phone) ---
        if p == "/photos" and method == "POST":
            self.need_space()
            car = self.own_car(con, me, int(q.get("car_id", 0)))
            data = self.body()
            if len(data) > MAX_PHOTO:
                raise ApiError(413, "Photo too big (the app should shrink it, try again).")
            if not data.startswith(b"\xff\xd8"):
                raise ApiError(400, "Photos must be JPEG.")
            n = con.execute("SELECT COUNT(*) FROM photos WHERE car_id=?", (car["id"],)).fetchone()[0]
            if n >= PHOTOS_PER_CAR:
                raise ApiError(400, f"This car already has {PHOTOS_PER_CAR} photos. Delete one first.")
            fname = f"{car['id']}-{now()}-{secrets.token_hex(4)}.jpg"
            with open(os.path.join(PHOTO_DIR, fname), "wb") as f:
                f.write(data)
            cur = con.execute("INSERT INTO photos(member_id,car_id,file,bytes,created) VALUES(?,?,?,?,?)",
                              (me["id"], car["id"], fname, len(data), now()))
            if q.get("cover") == "1" or not car["photo_id"]:
                con.execute("UPDATE cars SET photo_id=? WHERE id=?", (cur.lastrowid, car["id"]))
            con.commit()
            return self.send_json({"ok": True, "id": cur.lastrowid})

        m = re.fullmatch(r"/photos/(\d+)", p)
        if m and method == "DELETE":
            ph = con.execute("SELECT * FROM photos WHERE id=?", (int(m.group(1)),)).fetchone()
            if not ph:
                raise ApiError(404, "Not found")
            if ph["member_id"] != me["id"] and not me["is_admin"]:
                raise ApiError(403, "Not your photo")
            try:
                os.remove(os.path.join(PHOTO_DIR, ph["file"]))
            except OSError:
                pass
            con.execute("DELETE FROM photos WHERE id=?", (ph["id"],))
            con.execute("UPDATE cars SET photo_id=NULL WHERE photo_id=?", (ph["id"],))
            con.execute("UPDATE posts SET photo_id=NULL WHERE photo_id=?", (ph["id"],))
            con.commit()
            return self.send_json({"ok": True})

        # --- scores ---
        if p == "/scores" and method == "POST":
            b = self.json_body()
            car = self.own_car(con, me, int(b.get("car_id") or 0))
            kind = b.get("kind")
            if kind not in KINDS:
                raise ApiError(400, "Pick wheelie, jump or drive time.")
            try:
                value = round(float(b.get("value")), 2)
            except (TypeError, ValueError):
                raise ApiError(400, "Type the time as a number, like 3.4")
            if not (0 < value <= KINDS[kind]["max"]):
                raise ApiError(400, "That number looks off.")
            log_text = b.get("log_text") or ""
            graph = log_file = None
            if log_text:
                self.need_space()
                if len(log_text.encode()) > MAX_LOG:
                    raise ApiError(413, "That log file is too big (512 KB max).")
                graph = graph_from_log(log_text)
                log_file = save_log(f"score-{car['id']}", log_text)
            cur = con.execute("INSERT INTO scores(car_id,member_id,kind,value,note,graph,log_file,log_name,created) VALUES(?,?,?,?,?,?,?,?,?)",
                              (car["id"], me["id"], kind, value, clean(b.get("note"), 200),
                               json.dumps(graph) if graph else None, log_file,
                               clean(b.get("log_name"), 80) or None, now()))
            sid = cur.lastrowid
            prev = con.execute("SELECT MAX(value) FROM scores WHERE car_id=? AND kind=? AND id<>?", (car["id"], kind, sid)).fetchone()[0]
            pb = prev is None or value > prev
            con.execute("INSERT INTO posts(member_id,car_id,kind,score_id,text,created) VALUES(?,?,?,?,?,?)",
                        (me["id"], car["id"], "score", sid, "PB" if pb else "", now()))
            con.commit()
            return self.send_json({"ok": True, "id": sid, "personal_best": pb, "graph": bool(graph)})

        m = re.fullmatch(r"/scores/(\d+)", p)
        if m and method == "DELETE":
            s = con.execute("SELECT * FROM scores WHERE id=?", (int(m.group(1)),)).fetchone()
            if not s:
                raise ApiError(404, "Not found")
            if s["member_id"] != me["id"] and not me["is_admin"]:
                raise ApiError(403, "Not yours")
            if s["log_file"]:
                try:
                    os.remove(os.path.join(LOG_DIR, s["log_file"]))
                except OSError:
                    pass
            for pr in con.execute("SELECT id FROM posts WHERE score_id=?", (s["id"],)).fetchall():
                con.execute("DELETE FROM likes WHERE post_id=?", (pr["id"],))
                con.execute("DELETE FROM comments WHERE post_id=?", (pr["id"],))
            con.execute("DELETE FROM posts WHERE score_id=?", (s["id"],))
            con.execute("DELETE FROM scores WHERE id=?", (s["id"],))
            con.commit()
            return self.send_json({"ok": True})

        if p == "/leaders":
            out = []
            week = now() - 7 * 86400
            for k, v in KINDS.items():
                agg = "SUM" if k == "drive" else "MAX"
                best = None
                for since, label in ((week, "This week"), (0, "All time")):
                    r = con.execute(f"""SELECT m.name driver, m.id member_id, c.name car, c.id car_id, {agg}(s.value) value
                        FROM scores s JOIN cars c ON c.id=s.car_id JOIN members m ON m.id=s.member_id
                        WHERE s.kind=? AND s.created>=? GROUP BY c.id ORDER BY value DESC LIMIT 1""", (k, since)).fetchone()
                    if r:
                        best = dict(r, when=label)
                        break
                out.append({"kind": k, "label": v["label"], "leader": best})
            return self.send_json({"leaders": out})

        if p == "/ranks":
            kind = q.get("kind", "wheelie")
            if kind not in KINDS:
                raise ApiError(400, "Unknown board")
            since = now() - 7 * 86400 if q.get("range") == "week" else 0
            agg = "SUM" if kind == "drive" else "MAX"
            r = rows(con.execute(f"""
                SELECT c.id car_id, c.name car, c.model, m.name driver, m.id member_id,
                       {agg}(s.value) value, COUNT(*) runs
                FROM scores s JOIN cars c ON c.id=s.car_id JOIN members m ON m.id=s.member_id
                WHERE s.kind=? AND s.created>=?
                GROUP BY c.id ORDER BY value DESC LIMIT 50""", (kind, since)))
            return self.send_json({"kind": kind, "rows": r, "me": me["id"]})

        # --- feed ---
        if p == "/feed":
            flt = q.get("filter", "all")
            where, args = "", []
            if flt in KINDS:
                where, args = "WHERE s.kind=?", [flt]
            elif flt == "scores":
                where = "WHERE p.kind IN ('score','medal')"
            elif flt == "builds":
                where = "WHERE p.kind='build'"
            before = int(q.get("before") or 0)
            if before:
                where += (" AND" if where else "WHERE") + " p.id<?"
                args.append(before)
            feed = feed_rows(con, me["id"], where, args)
            return self.send_json({"posts": feed, "now": now()})

        if p == "/posts" and method == "POST":
            b = self.json_body()
            text = clean(b.get("text"))
            link = clean(b.get("link"), 300)
            if link and not re.match(r"https://", link):
                raise ApiError(400, "Links must start with https://")
            car_id = b.get("car_id")
            if car_id:
                self.own_car(con, me, int(car_id))
            photo_id = b.get("photo_id")
            if photo_id:
                ph = con.execute("SELECT member_id FROM photos WHERE id=?", (int(photo_id),)).fetchone()
                if not ph or ph["member_id"] != me["id"]:
                    raise ApiError(400, "Bad photo")
            if not (text or photo_id or link):
                raise ApiError(400, "Write something or add a photo.")
            cur = con.execute("INSERT INTO posts(member_id,car_id,kind,text,photo_id,link,created) VALUES(?,?,?,?,?,?,?)",
                              (me["id"], car_id, "build", text, photo_id, link, now()))
            con.commit()
            return self.send_json({"ok": True, "id": cur.lastrowid})

        m = re.fullmatch(r"/posts/(\d+)(/like|/comments)?", p)
        if m:
            pid = int(m.group(1))
            post = con.execute("SELECT * FROM posts WHERE id=?", (pid,)).fetchone()
            if not post:
                raise ApiError(404, "That post is gone.")
            sub = m.group(2)
            if sub == "/like" and method == "POST":
                if con.execute("SELECT 1 FROM likes WHERE post_id=? AND member_id=?", (pid, me["id"])).fetchone():
                    con.execute("DELETE FROM likes WHERE post_id=? AND member_id=?", (pid, me["id"]))
                else:
                    con.execute("INSERT INTO likes VALUES(?,?)", (pid, me["id"]))
                con.commit()
                return self.send_json({"ok": True})
            if sub == "/comments" and method == "GET":
                return self.send_json({"comments": rows(con.execute(
                    "SELECT x.id,x.text,x.created,x.member_id,m.name driver FROM comments x JOIN members m ON m.id=x.member_id WHERE post_id=? ORDER BY x.id", (pid,)))})
            if sub == "/comments" and method == "POST":
                text = clean(self.json_body().get("text"), 300)
                if not text:
                    raise ApiError(400, "Empty comment")
                con.execute("INSERT INTO comments(post_id,member_id,text,created) VALUES(?,?,?,?)", (pid, me["id"], text, now()))
                con.commit()
                return self.send_json({"ok": True})
            if sub is None and method == "DELETE":
                if post["member_id"] != me["id"] and not me["is_admin"]:
                    raise ApiError(403, "Not your post")
                con.execute("DELETE FROM likes WHERE post_id=?", (pid,))
                con.execute("DELETE FROM comments WHERE post_id=?", (pid,))
                con.execute("DELETE FROM posts WHERE id=?", (pid,))
                con.commit()
                return self.send_json({"ok": True})

        # --- help requests ("Send my log for help") ---
        if p == "/help" and method == "POST":
            self.need_space()
            b = self.json_body()
            car_id = b.get("car_id")
            if car_id:
                self.own_car(con, me, int(car_id))
            log_text = b.get("log_text") or ""
            if len(log_text.encode()) > MAX_LOG:
                raise ApiError(413, "That log file is too big (512 KB max).")
            month_ago = now() - 30 * 86400
            n = con.execute("SELECT COUNT(*) FROM help WHERE member_id=? AND created>?", (me["id"], month_ago)).fetchone()[0]
            if n >= 1 and not me["is_admin"]:
                raise ApiError(429, "Tune-up help is once a month. Message Matt if it's urgent.")
            note = clean(b.get("note"), 1000)
            if not (note or log_text):
                raise ApiError(400, "Tell us what's wrong or attach a log.")
            log_file = save_log(f"help-{me['id']}", log_text) if log_text else None
            con.execute("INSERT INTO help(member_id,car_id,note,log_file,log_name,created) VALUES(?,?,?,?,?,?)",
                        (me["id"], car_id, note, log_file, clean(b.get("log_name"), 80) or None, now()))
            con.commit()
            return self.send_json({"ok": True})

        # --- admin (Matt) ---
        if p.startswith("/admin"):
            if not me["is_admin"]:
                raise ApiError(403, "Admins only")
            if p == "/admin" and method == "GET":
                return self.send_json({
                    "members": rows(con.execute("SELECT id,name,is_admin,founder_no,created FROM members ORDER BY id")),
                    "invites": rows(con.execute("SELECT code,name,is_admin,created FROM invites WHERE used_by IS NULL AND member_id IS NULL ORDER BY created DESC")),
                    "help": rows(con.execute("""SELECT h.*, m.name driver, c.name car FROM help h
                        JOIN members m ON m.id=h.member_id LEFT JOIN cars c ON c.id=h.car_id ORDER BY h.id DESC LIMIT 50""")),
                    "disk": {"free": disk_free(), "photos": folder_bytes(PHOTO_DIR),
                             "logs": folder_bytes(LOG_DIR), "db": os.path.getsize(DB_PATH),
                             "backups": folder_bytes(BACKUP_DIR), "data_dir": DATA},
                    "leds": led_settings(con) if _active("pit-leds") in ("active", "activating") else None,
                })
            if p == "/admin/leds" and method == "POST":
                b = self.json_body()
                cur = led_settings(con)
                if "on" in b:
                    cur["on"] = bool(b["on"])
                if "night" in b:
                    cur["night"] = bool(b["night"])
                if "brightness" in b:
                    try:
                        cur["brightness"] = max(1, min(100, int(b["brightness"])))
                    except (TypeError, ValueError):
                        raise ApiError(400, "Bad brightness")
                for k in ("night_from", "night_to"):
                    if k in b:
                        v = str(b[k])
                        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
                            raise ApiError(400, "Use a time like 22:00")
                        cur[k] = v
                con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('leds',?)", (json.dumps(cur),))
                con.commit()
                return self.send_json({"ok": True, "leds": cur})
            if p == "/admin/pi" and method == "GET":
                return self.send_json(pi_info())
            if p == "/admin/leds/test" and method == "POST":
                LED_EVENTS["test"] = now()
                return self.send_json({"ok": True})
            if p == "/admin/invites" and method == "POST":
                b = self.json_body()
                code = make_code()
                name = clean(b.get("name"), 30)
                car = b.get("car") if isinstance(b.get("car"), dict) else {}
                if clean(car.get("name"), 60):  # ready-made account with their car already in it
                    mid = make_ready_account(con, name or "Driver", car)
                    con.execute("INSERT INTO invites(code,name,is_admin,created_by,created,member_id) VALUES(?,?,0,?,?,?)",
                                (code, name, me["id"], now(), mid))
                else:
                    con.execute("INSERT INTO invites(code,name,is_admin,created_by,created) VALUES(?,?,?,?,?)",
                                (code, name, 1 if b.get("admin") else 0, me["id"], now()))
                con.commit()
                return self.send_json({"ok": True, "code": code})
            m = re.fullmatch(r"/admin/invites/([A-Z0-9\-]+)", p)
            if m and method == "DELETE":
                con.execute("DELETE FROM invites WHERE code=? AND used_by IS NULL", (m.group(1),))
                con.commit()
                return self.send_json({"ok": True})
            if p == "/admin/medals" and method == "POST":
                b = self.json_body()
                mid, medal = int(b.get("member_id") or 0), b.get("medal_id")
                if medal not in GIVEN_MEDALS or not con.execute("SELECT 1 FROM members WHERE id=?", (mid,)).fetchone():
                    raise ApiError(400, "Pick a driver and an award.")
                period = str(now()) if medal in REPEATABLE else ""
                if not give_medal(con, mid, medal, clean(b.get("detail"), 120), period=period, given_by=me["id"]):
                    raise ApiError(400, "They already have that one.")
                con.commit()
                return self.send_json({"ok": True})
            if p == "/admin/medals" and method == "DELETE":
                b = self.json_body()
                con.execute("DELETE FROM medals WHERE member_id=? AND medal_id=?", (int(b.get("member_id") or 0), b.get("medal_id")))
                con.execute("DELETE FROM posts WHERE member_id=? AND kind='medal' AND text=?", (int(b.get("member_id") or 0), b.get("medal_id")))
                con.commit()
                return self.send_json({"ok": True})
            m = re.fullmatch(r"/admin/members/(\d+)", p)
            if m and method == "POST":
                b = self.json_body()
                fn = b.get("founder_no")
                con.execute("UPDATE members SET founder_no=? WHERE id=?",
                            (int(fn) if fn not in (None, "") else None, int(m.group(1))))
                check_medals(con, int(m.group(1)))
                con.commit()
                return self.send_json({"ok": True})
            m = re.fullmatch(r"/admin/help/(\d+)(/log|/done)", p)
            if m:
                h = con.execute("SELECT * FROM help WHERE id=?", (int(m.group(1)),)).fetchone()
                if not h:
                    raise ApiError(404, "Not found")
                if m.group(2) == "/log" and method == "GET":
                    if not h["log_file"]:
                        raise ApiError(404, "No log (already deleted)")
                    path = os.path.join(LOG_DIR, h["log_file"])
                    with open(path, "rb") as f:
                        data = f.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Disposition", f'attachment; filename="help-{h["id"]}.txt"')
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if m.group(2) == "/done" and method == "POST":
                    if h["log_file"]:
                        try:
                            os.remove(os.path.join(LOG_DIR, h["log_file"]))
                        except OSError:
                            pass
                    con.execute("UPDATE help SET status='done', log_file=NULL WHERE id=?", (h["id"],))
                    con.commit()
                    return self.send_json({"ok": True})

        raise ApiError(404, "Not found")


def main():
    need = os.environ.get("GARAGE_REQUIRE_MOUNT")
    if need and not os.path.ismount(need):
        # Never fall back to the SD card: wait for the USB drive instead.
        print(f"USB drive not mounted at {need} - not starting.", flush=True)
        sys.exit(1)
    uuid = os.environ.get("GARAGE_REQUIRE_UUID")
    if need and uuid:
        try:
            dev = os.stat(os.path.realpath("/dev/disk/by-uuid/" + uuid)).st_rdev
            ok = os.stat(need).st_dev == dev
        except OSError:
            ok = False
        if not ok:
            print(f"{need} is not the drive with UUID {uuid} - not starting.", flush=True)
            sys.exit(1)
    if need and not os.path.realpath(DATA).startswith(os.path.realpath(need) + os.sep):
        print("GARAGE_DATA must be inside the required drive - not starting.", flush=True)
        sys.exit(1)
    setup()
    threading.Thread(target=housekeeping, daemon=True).start()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Pit Brain Garage on port {PORT}, data in {DATA}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
