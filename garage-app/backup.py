#!/usr/bin/env python3
"""Copies the Garage (database + photos) to a second place, and proves the copy works.

  python3 backup.py make    DATA_FOLDER BACKUP_FOLDER
  python3 backup.py check   BACKUP_FOLDER               practice restore, changes nothing
  python3 backup.py restore BACKUP_FOLDER NEW_FOLDER    NEW_FOLDER must not hold a Garage yet

BACKUP_FOLDER must already exist: if its drive isn't plugged in, this stops instead of quietly
filling the wrong disk. Raw log files are not copied (they are deleted after 90 days anyway).
"""
import glob
import os
import shutil
import sqlite3
import sys
import tempfile
import time

KEEP = 7


def _photos(db_file):
    con = sqlite3.connect(db_file)
    try:
        return dict(con.execute("SELECT file, bytes FROM photos"))
    finally:
        con.close()


def _copies(dest):
    return sorted(glob.glob(os.path.join(dest, "garage-*.db")))


def make(data, dest):
    if not os.path.isdir(dest):
        raise RuntimeError(f"Backup folder {dest} isn't there. Is the drive plugged in?")
    pdir = os.path.join(dest, "photos")
    os.makedirs(pdir, exist_ok=True)
    target = os.path.join(dest, time.strftime("garage-%Y-%m-%d.db"))
    part = target + ".part"
    if os.path.exists(part):
        os.remove(part)
    src = sqlite3.connect(os.path.join(data, "garage.db"), timeout=30)
    dst = sqlite3.connect(part)
    try:
        src.backup(dst)
        dst.execute("PRAGMA journal_mode=DELETE")
        if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("The copied database is damaged.")
    finally:
        dst.close()
        src.close()
    os.replace(part, target)
    for f, size in _photos(target).items():
        a, b = os.path.join(data, "photos", f), os.path.join(pdir, f)
        if os.path.exists(a) and not (os.path.exists(b) and os.path.getsize(b) == size):
            shutil.copyfile(a, b + ".part")
            os.replace(b + ".part", b)
    for old in _copies(dest)[:-KEEP]:
        os.remove(old)
    # a deleted photo leaves the backup once no kept copy of the database mentions it
    wanted = set()
    for c in _copies(dest):
        wanted.update(_photos(c))
    for f in os.listdir(pdir):
        if f not in wanted:
            os.remove(os.path.join(pdir, f))
    return check(dest)


def check(dest):
    copies = _copies(dest)
    if not copies:
        raise RuntimeError("No backup found.")
    with tempfile.TemporaryDirectory() as tmp:
        trial = os.path.join(tmp, "garage.db")
        shutil.copyfile(copies[-1], trial)
        con = sqlite3.connect(trial)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("The newest backup is damaged.")
            out = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                   for t in ("members", "cars", "scores", "photos")}
        finally:
            con.close()
        missing = [f for f, size in _photos(trial).items()
                   if not os.path.exists(os.path.join(dest, "photos", f))
                   or os.path.getsize(os.path.join(dest, "photos", f)) != size]
    out.update(file=os.path.basename(copies[-1]), missing_photos=len(missing))
    return out


def restore(dest, new):
    if os.path.exists(os.path.join(new, "garage.db")):
        raise RuntimeError(f"{new} already holds a Garage. Pick an empty folder.")
    out = check(dest)
    os.makedirs(os.path.join(new, "photos"), exist_ok=True)
    for f in os.listdir(os.path.join(dest, "photos")):
        shutil.copyfile(os.path.join(dest, "photos", f), os.path.join(new, "photos", f))
    shutil.copyfile(os.path.join(dest, out["file"]), os.path.join(new, "garage.db"))
    return out


if __name__ == "__main__":
    cmds = {"make": (make, 2), "check": (check, 1), "restore": (restore, 2)}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds or len(sys.argv) - 2 != cmds[sys.argv[1]][1]:
        sys.exit(__doc__)
    try:
        r = cmds[sys.argv[1]][0](*sys.argv[2:])
    except (RuntimeError, OSError, sqlite3.Error) as e:
        sys.exit(f"FAILED: {e}")
    print(f"OK {r['file']}: {r['members']} drivers, {r['cars']} cars, {r['scores']} runs, "
          f"{r['photos']} photos ({r['missing_photos']} missing)")
