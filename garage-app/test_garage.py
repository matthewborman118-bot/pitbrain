#!/usr/bin/env python3
"""Runs the real server on a throwaway folder and uses it like phones and cars do.   python3 test_garage.py"""
import glob
import hashlib
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import backup  # noqa: E402

def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


JPEG = b"\xff\xd8" + b"x" * 500


class Garage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.data, self.mail, self.second = (os.path.join(self.tmp, d) for d in ("data", "mail", "second"))
        os.makedirs(self.second)
        self.proc = None
        self.start()
        self.admin = self.join(read(os.path.join(self.data, "FIRST_INVITE.txt")).strip(), "Matt")

    def start(self, **env):
        if self.proc:
            self.stop()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        e = dict(os.environ, GARAGE_DATA=self.data, GARAGE_PORT=str(self.port), GARAGE_HOST="127.0.0.1", GARAGE_MIN_FREE="1",
                 GARAGE_MAIL_OUTBOX=self.mail, GARAGE_SUPPORT_EMAIL="help@pit.test", GARAGE_BACKUP2=self.second,
                 GARAGE_PUBLIC_URL="https://garage.test", PYTHONDONTWRITEBYTECODE="1")
        e.update(env)
        self.proc = subprocess.Popen([sys.executable, os.path.join(HERE, "server.py")], env=e,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                return self.call("/me")
            except urllib.error.URLError:
                time.sleep(.05)
        self.fail("server didn't start")

    def stop(self):
        self.proc.terminate()
        self.proc.wait()

    def tearDown(self):
        self.stop()
        shutil.rmtree(self.tmp)

    def raw(self, path, body=None, cookie="", method=None, **headers):
        data = body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode()
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method,
                                   headers=dict({k.replace("_", "-"): v for k, v in headers.items()}, Cookie=cookie))
        try:
            with urllib.request.urlopen(r) as x:
                return x.status, x.read(), x.headers
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read(), e.headers

    def call(self, path, body=None, cookie="", method=None, **headers):
        st, data, h = self.raw("/api" + path, body, cookie, method, **headers)
        return st, json.loads(data), (h.get("Set-Cookie") or "").split(";")[0]

    def join(self, code, name="", **h):
        st, d, ck = self.call("/join", {"code": code, "name": name}, **h)
        self.assertEqual(st, 200, d)
        return ck

    def driver(self, name):
        return self.join(self.call("/admin/invites", {"name": name}, self.admin)[1]["code"], name)

    def mails(self, to, n=1):
        for _ in range(60):
            out = [t for t in (read(f) for f in sorted(glob.glob(self.mail + "/*.txt"))) if t.startswith(f"To: {to}\n")]
            if len(out) >= n:
                return out
            time.sleep(.05)
        self.fail(f"no email to {to}")

    def code_for(self, to, n=1):
        return re.search(r"\b\d{6}\b", self.mails(to, n)[-1]).group()

    def add_email(self, ck, email):
        self.assertEqual(self.call("/email/start", {"email": email}, ck)[0], 200)
        st, d, _ = self.call("/email/verify", {"email": email, "code": self.code_for(email)}, ck)
        self.assertEqual(st, 200, d)

    def car(self, ck, name="Rusty"):
        cid = self.call("/cars", {"name": name}, ck)[1]["id"]
        return cid, self.call(f"/cars/{cid}/key", {}, ck)[1]["key"]

    def run_(self, key, run, value=2.0, **k):
        return self.call("/car-upload", dict({"kind": "wheelie", "value": value, "run_id": run}, **k), X_Car_Key=key)

    def test_lost_phone_gets_back_in_by_email(self):
        ck = self.driver("Sam")
        self.add_email(ck, "sam@x.test")
        self.assertEqual(self.call("/me", cookie=ck)[1]["email"], "sam@x.test")
        self.call("/email-code", {"email": " SAM@x.test"})
        code = self.code_for("sam@x.test", 2)
        st, _, new = self.call("/email-login", {"email": "sam@x.test", "code": code})
        self.assertEqual((st, self.call("/me", cookie=new)[1]["name"]), (200, "Sam"))
        self.assertEqual(self.call("/email-login", {"email": "sam@x.test", "code": code})[0], 400, "a code works once")

    def test_admin_lets_a_locked_out_driver_back_in(self):
        ck = self.driver("Sam")
        self.car(ck)
        mid = self.call("/me", cookie=ck)[1]["id"]
        self.assertEqual(self.call(f"/admin/members/{mid}/code", {}, ck)[0], 403)
        first = self.call(f"/admin/members/{mid}/code", {}, self.admin)[1]["code"]
        self.assertTrue(self.call("/me", cookie=ck)[1]["signed_in"], "the old phone stays in unless it was lost")
        code = self.call(f"/admin/members/{mid}/code", {"sign_out": True}, self.admin)[1]["code"]
        self.assertFalse(self.call("/me", cookie=ck)[1]["signed_in"])
        self.assertEqual(self.call("/join", {"code": first})[0], 400, "only the newest code works")
        me = self.call("/me", cookie=self.join(code))[1]
        self.assertEqual((me["id"], len(me["cars"])), (mid, 1))

    def test_admin_test_email(self):
        self.assertEqual(self.call("/admin/mail-test", {}, self.admin)[0], 400)
        self.add_email(self.admin, "matt@x.test")
        self.assertEqual(self.call("/admin/mail-test", {}, self.admin)[0], 200)
        self.assertIn("test", self.mails("matt@x.test", 2)[-1])
        self.start(GARAGE_MAIL_OUTBOX="", GARAGE_SMTP_HOST="127.0.0.1", GARAGE_SMTP_PORT="1", GARAGE_MAIL_FROM="g@x.test")
        self.assertEqual(self.call("/admin/mail-test", {}, self.admin)[0], 502)

    def test_admin_turns_email_on(self):
        pw = os.path.join(self.tmp, "pw")
        smtp = dict(GARAGE_MAIL_OUTBOX="", GARAGE_SMTP_HOST="127.0.0.1", GARAGE_SMTP_PORT="1", GARAGE_SMTP_USER="g@x.test", GARAGE_SMTP_PASS_FILE=pw)
        self.start(**smtp)
        self.assertFalse(self.call("/me")[1]["email_on"])
        self.assertTrue(self.call("/admin", cookie=self.admin)[1]["mail"]["waiting"])
        self.assertEqual(self.call("/admin/mail-password", {"password": "abcd efgh ijkl mnop"}, self.driver("Sam"))[0], 403)
        self.assertEqual(self.call("/admin/mail-password", {"password": "abcd efgh ijkl mnop"}, self.admin)[0], 502)
        self.assertEqual(glob.glob(pw + "*"), [], "a password that doesn't work isn't kept")
        with open(pw, "w") as f:
            f.write("x")
        self.assertTrue(self.call("/me")[1]["email_on"], "on without a restart")

    def test_email_code_burns_after_five_wrong_tries(self):
        self.add_email(self.driver("Sam"), "sam@x.test")
        self.call("/email-code", {"email": "sam@x.test"})
        code = self.code_for("sam@x.test", 2)
        for i in range(5):
            self.assertEqual(self.call("/email-login", {"email": "sam@x.test", "code": "x"})[0], 400)
        self.assertEqual(self.call("/email-login", {"email": "sam@x.test", "code": code})[0], 400)

    def test_email_answers_never_reveal_accounts_and_stay_private(self):
        ck = self.driver("Sam")
        self.add_email(ck, "sam@x.test")
        self.assertEqual(self.call("/email-code", {"email": "sam@x.test"})[:2], self.call("/email-code", {"email": "no@x.test"})[:2])
        other = self.driver("Lee")
        for path in ("/members", "/members/2", "/feed"):
            self.assertNotIn("sam@x.test", json.dumps(self.call(path, cookie=other)[1]))
        # Lee can't take Sam's email, or use a code meant for someone else
        self.call("/email/start", {"email": "sam@x.test"}, other)
        self.assertIn("already belongs", self.mails("sam@x.test", 3)[-1])

    def test_sign_out_and_everywhere(self):
        a = self.driver("Sam")
        b = self.join(self.call("/device-code", {}, a)[1]["code"])
        self.assertNotEqual(a, b)
        self.call("/signout", {}, a)
        self.assertEqual((self.call("/feed", cookie=a)[0], self.call("/feed", cookie=b)[0]), (401, 200))
        c = self.join(self.call("/device-code", {}, b)[1]["code"])
        self.call("/signout", {"everywhere": True}, c)
        self.assertEqual((self.call("/feed", cookie=b)[0], self.call("/feed", cookie=c)[0]), (401, 401))

    def test_upgrade_keeps_phones_signed_in(self):
        self.stop()
        con = sqlite3.connect(self.data + "/garage.db")
        con.execute("DELETE FROM sessions")
        con.execute("DELETE FROM settings WHERE key='sessions_moved'")
        tok = con.execute("SELECT token FROM members").fetchone()[0]
        con.commit()
        self.proc = None
        self.start()
        self.assertEqual(self.call("/me", cookie="garage=" + tok)[1]["name"], "Matt")
        self.call("/signout", {}, "garage=" + tok)
        self.start()
        self.assertFalse(self.call("/me", cookie="garage=" + tok)[1]["signed_in"], "a restart must not bring it back")
        self.assertEqual(con.execute("SELECT COUNT(*) FROM sessions WHERE hash=?", (hashlib.sha256(tok.encode()).hexdigest(),)).fetchone()[0], 0)
        con.close()

    def test_wrong_codes_only_block_the_person_typing_them(self):
        good = self.call("/admin/invites", {"name": "Lee"}, self.admin)[1]["code"]
        for i in range(10):
            self.assertEqual(self.call("/join", {"code": "BAD"}, X_Forwarded_For="1.1.1.1")[0], 400)
        self.assertEqual(self.call("/join", {"code": "BAD"}, X_Forwarded_For="1.1.1.1")[0], 429)
        self.assertEqual(self.call("/join", {"code": "BAD"}, X_Forwarded_For="9.9.9.9, 1.1.1.1")[0], 429, "a made-up address doesn't help")
        self.join(good, "Lee", X_Forwarded_For="2.2.2.2")

    def test_old_device_code_stops_working(self):
        ck = self.driver("Sam")
        self.call("/me", cookie=ck)
        code = self.call("/device-code", {}, ck)[1]["code"]
        con = sqlite3.connect(self.data + "/garage.db")
        con.execute("UPDATE invites SET created=created-90000 WHERE code=?", (code,))
        con.commit()
        con.close()
        self.assertEqual(self.call("/join", {"code": code})[0], 400)

    def test_connect_a_car(self):
        ck = self.driver("Sam")
        cid, key = self.car(ck)
        self.assertEqual(self.call(f"/cars/{cid}/key", {}, ck)[1]["key"], key, "asking again must not cut off the car")
        self.assertFalse(self.call(f"/cars/{cid}", cookie=ck)[1]["car"]["auto_sync"])
        self.assertEqual(self.run_(key, "r1")[0], 200)
        c = self.call(f"/cars/{cid}", cookie=ck)[1]["car"]
        self.assertTrue(c["auto_sync"] and c["last_sync"])
        self.assertNotIn(key, json.dumps([self.call(f"/cars/{cid}", cookie=ck)[1], self.call("/me", cookie=ck)[1]]))
        self.assertEqual(self.call(f"/cars/{cid}/key", {}, self.driver("Lee"))[0], 403)
        new = self.call(f"/cars/{cid}/key", {"new": True}, ck)[1]["key"]
        self.assertEqual((self.run_(key, "r2")[0], self.run_(new, "r2")[0]), (403, 200))

    def test_no_typed_in_scores(self):
        ck = self.driver("Sam")
        cid, key = self.car(ck)
        self.assertEqual(self.call("/scores", {"car_id": cid, "kind": "wheelie", "value": 99}, ck)[0], 404)
        self.run_(key, "r1", 2.5)
        con = sqlite3.connect(self.data + "/garage.db")   # one typed in before this version
        con.execute("INSERT INTO scores(car_id,member_id,kind,value,created) VALUES(?,2,'wheelie',99,?)", (cid, int(time.time())))
        con.commit()
        con.close()
        self.assertEqual([r["value"] for r in self.call("/ranks", cookie=ck)[1]["rows"]], [2.5])
        self.assertEqual(self.call("/leaders", cookie=ck)[1]["leaders"][0]["leader"]["value"], 2.5)

    def test_support_back_and_forth(self):
        ck, lee = self.driver("Sam"), self.driver("Lee")
        self.add_email(ck, "sam@x.test")
        for i in range(3):
            self.assertEqual(self.call("/help", {"note": f"won't connect {i}"}, ck)[0], 200, "setup help isn't once a month")
        self.assertEqual(self.call("/help", {"note": "t", "kind": "tuneup"}, ck)[0], 200)
        self.assertEqual(self.call("/help", {"note": "t", "kind": "tuneup"}, ck)[0], 429)
        self.assertIn("won't connect 0", self.mails("help@pit.test", 4)[0])
        self.assertEqual(self.call("/unread", cookie=self.admin)[1]["support"], 4)
        self.assertEqual(self.call("/help/1/reply", {"text": "hi"}, lee)[0], 404)
        self.call("/help/1/reply", {"text": "Try Send now"}, self.admin)
        self.assertEqual(self.call("/unread", cookie=ck)[1]["support"], 1)
        self.assertIn("Try Send now", self.mails("sam@x.test", 2)[-1])
        mine = self.call("/help", cookie=ck)[1]["help"][-1]
        self.assertEqual((mine["status"], mine["messages"][0]["text"], mine["messages"][0]["staff"]), ("answered", "Try Send now", 1))
        self.assertEqual(self.call("/unread", cookie=ck)[1]["support"], 0)
        self.assertEqual(self.call("/help", cookie=lee)[1]["help"], [])

    def test_delete_account_removes_everything(self):
        ck, lee = self.driver("Sam"), self.driver("Lee")
        self.add_email(ck, "sam@x.test")
        cid, key = self.car(ck)
        ph = self.call(f"/photos?car_id={cid}", JPEG, ck)[1]["id"]
        self.run_(key, "r1", 6, log_text="t_ms,pitch\n0,1\n50,20\n100,30\n")
        self.call("/posts", {"text": "hello", "photo_id": ph, "car_id": cid}, ck)
        post = self.call("/feed", cookie=lee)[1]["posts"][0]["id"]
        self.call(f"/posts/{post}/comments", {"text": "nice"}, lee)
        self.call(f"/posts/{post}/like", {}, lee)
        self.call("/messages/3", {"text": "yo"}, ck)
        self.call("/help", {"note": "x", "log_text": "log"}, ck)
        self.assertEqual(self.call("/account/delete", {"confirm": "no"}, ck)[0], 400)
        self.assertEqual(self.call("/account/delete", {"confirm": "delete"}, ck)[0], 200)
        self.assertEqual(self.call("/feed", cookie=ck)[0], 401)
        self.assertEqual(self.run_(key, "r2")[0], 403)
        self.assertEqual(os.listdir(self.data + "/photos") + os.listdir(self.data + "/logs"), [])
        con = sqlite3.connect(self.data + "/garage.db")
        for t, col in (("cars", "member_id"), ("scores", "member_id"), ("posts", "member_id"), ("photos", "member_id"), ("medals", "member_id"),
                       ("help", "member_id"), ("sessions", "member_id"), ("messages", "from_id"), ("invites", "used_by"), ("members", "id")):
            self.assertEqual(con.execute(f"SELECT COUNT(*) FROM {t} WHERE {col}=2").fetchone()[0], 0, t)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM comments").fetchone()[0] + con.execute("SELECT COUNT(*) FROM likes").fetchone()[0], 0)
        con.close()
        self.assertEqual(self.call("/feed", cookie=lee)[0], 200)
        self.assertEqual(self.call("/account/delete", {"confirm": "DELETE"}, self.admin)[0], 400, "the only admin stays")

    def test_second_backup_restores(self):
        ck = self.driver("Sam")
        cid, _ = self.car(ck)
        ph = self.call(f"/photos?car_id={cid}", JPEG, ck)[1]["id"]
        r = backup.make(self.data, self.second)
        self.assertEqual((r["members"], r["photos"], r["missing_photos"]), (2, 1, 0))
        new = os.path.join(self.tmp, "new")
        backup.restore(self.second, new)
        self.assertRaises(RuntimeError, backup.restore, self.second, new)
        self.data = new
        self.start(GARAGE_BACKUP2="")
        self.assertEqual(self.raw(f"/photos/{ph}.jpg", cookie=ck)[1], JPEG, "restored Garage works and Sam is still signed in")
        os.remove(glob.glob(self.second + "/photos/*")[0])
        self.assertEqual(backup.check(self.second)["missing_photos"], 1, "a broken backup must be noticed")
        self.assertRaises(RuntimeError, backup.make, self.data, self.tmp + "/not-plugged-in")

    def bell(self, ck):
        return [n["text"] for n in self.call("/notes", cookie=ck)[1]["notes"]]

    def test_bell_tells_people_what_happened(self):
        sam, lee = self.driver("Sam"), self.driver("Lee")
        _, sk = self.car(sam)
        _, lk = self.car(lee)
        self.call("/posts", {"text": "new tires"}, sam)
        post = self.call("/feed", cookie=lee)[1]["posts"][0]["id"]
        for _ in range(3):
            self.call(f"/posts/{post}/like", {}, lee)   # on, off, on
        self.call(f"/posts/{post}/comments", {"text": "nice"}, lee)
        self.call(f"/posts/{post}/comments", {"text": "thanks"}, sam)
        self.call(f"/posts/{post}/like", {}, sam)
        self.assertEqual(self.call("/unread", cookie=sam)[1]["notes"], 2)
        self.assertEqual(self.bell(sam), ["Lee commented: nice", "Lee liked your post"])
        self.assertEqual(self.call("/unread", cookie=sam)[1]["notes"], 0)
        self.assertEqual(self.bell(lee), ["Sam also commented: thanks"])
        self.run_(sk, "a", 2)
        self.run_(lk, "b", 3)
        self.assertIn("Lee took 1st place from you: longest wheelie 3.0 s", self.bell(sam))
        self.run_(sk, "old", 9, quiet=True)
        self.assertNotIn("9.0 s", " ".join(self.bell(lee)), "old runs sent in bulk stay quiet")

    def test_phone_is_woken_and_forgotten(self):
        import base64
        import http.server
        import threading
        got = []

        class Phone(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                got.append((self.path, self.headers["Authorization"], self.headers["TTL"]))
                self.send_response(410 if "gone" in self.path else 201)
                self.end_headers()

            def log_message(self, *a):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Phone)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        at = f"http://127.0.0.1:{srv.server_port}"
        self.start(GARAGE_PUSH_TEST_HOST=at)
        sam, lee = self.driver("Sam"), self.driver("Lee")
        for bad in ("http://192.168.1.1/x", "https://evil.test/x", "https://fcm.googleapis.com.evil.test/x", "https://fcm.googleapis.com:8443/x"):
            self.assertEqual(self.call("/push", {"url": bad}, sam)[0], 400, bad)
        self.assertEqual(self.call("/push", {"url": at + "/sam"}, sam)[0], 200)
        self.assertEqual(self.call("/push", {"url": at + "/gone"}, sam)[0], 200)
        self.call("/messages/2", {"text": "secret words"}, lee)
        for _ in range(100):
            if len(got) == 2:
                break
            time.sleep(.05)
        self.assertEqual({g[0] for g in got}, {"/sam", "/gone"})
        # the signature must be real: check it with openssl against the public key phones are given
        jwt, key = re.fullmatch(r"vapid t=(\S+), k=(\S+)", got[0][1]).groups()
        self.assertEqual(key, self.call("/me", cookie=sam)[1]["push_key"])
        body, sig = jwt.rsplit(".", 1)
        raw = base64.urlsafe_b64decode(sig + "==")
        self.assertEqual(len(raw), 64)
        ints = b"".join(b"\x02" + bytes([len(x)]) + x for x in ((b"\0" + n.lstrip(b"\0") if n.lstrip(b"\0")[0] > 127 else n.lstrip(b"\0")) for n in (raw[:32], raw[32:])))
        with open(self.tmp + "/sig", "wb") as f:
            f.write(b"\x30" + bytes([len(ints)]) + ints)
        with open(self.tmp + "/pub", "wb") as f:
            subprocess.run(["openssl", "ec", "-in", self.data + "/push-key.pem", "-pubout"], stdout=f, stderr=subprocess.DEVNULL, check=True)
        r = subprocess.run(["openssl", "dgst", "-sha256", "-verify", self.tmp + "/pub", "-signature", self.tmp + "/sig"], input=body.encode(), capture_output=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.call("/push-text", cookie=sam)[1], {"text": "New message from Lee", "link": "#chat/3"})
        con = sqlite3.connect(self.data + "/garage.db")
        self.addCleanup(con.close)
        for _ in range(60):
            left = [x[0] for x in con.execute("SELECT url FROM push_subs")]
            if len(left) == 1:
                break
            time.sleep(.05)
        self.assertEqual(left, [at + "/sam"])
        self.call("/signout", {}, sam)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM push_subs").fetchone()[0], 0, "a signed-out phone stays quiet")

    def test_block_and_report(self):
        sam, lee = self.driver("Sam"), self.driver("Lee")
        self.call("/posts", {"text": "mean post"}, lee)
        self.call("/posts", {"text": "sam post"}, sam)
        posts = {p["text"]: p["id"] for p in self.call("/feed", cookie=sam)[1]["posts"]}
        self.call(f"/posts/{posts['sam post']}/comments", {"text": "mean comment"}, lee)
        self.call("/messages/2", {"text": "mean"}, lee)
        self.assertEqual(self.call("/report", {"kind": "post", "id": posts["mean post"], "reason": "Rude"}, sam)[0], 200)
        self.assertIn("reported a post: Rude", self.mails("help@pit.test")[0])
        rep = self.call("/admin", cookie=self.admin)[1]["reports"][0]
        self.assertEqual((rep["driver"], rep["about"], rep["quote"]), ("Sam", "Lee", "mean post"))
        self.call(f"/admin/reports/{rep['id']}/done", {}, self.admin)
        self.assertEqual(self.call("/admin", cookie=self.admin)[1]["reports"], [])
        self.assertEqual(self.call("/block/3", {}, sam)[0], 200)
        self.assertEqual(self.call("/block/1", {}, sam)[0], 400)
        for me, other in ((sam, "mean post"), (lee, "sam post")):
            self.assertNotIn(other, [p["text"] for p in self.call("/feed", cookie=me)[1]["posts"]])
        self.assertEqual(self.call(f"/posts/{posts['sam post']}/comments", cookie=sam)[1]["comments"], [])
        self.assertEqual(self.call("/messages/2", {"text": "again"}, lee)[0], 403)
        self.assertEqual(self.call("/messages/3", {"text": "again"}, sam)[0], 403)
        self.assertEqual((self.call("/unread", cookie=sam)[1]["unread"], self.call("/messages", cookie=sam)[1]["conversations"]), (0, []))
        self.call("/block/3", cookie=sam, method="DELETE")
        self.assertEqual(self.call("/messages/2", {"text": "again"}, lee)[0], 200)

    def test_feed_pages_cover_everything_once(self):
        ck = self.driver("Sam")
        con = sqlite3.connect(self.data + "/garage.db")
        t = int(time.time())
        con.executemany("INSERT INTO posts(member_id,kind,text,created) VALUES(2,'build',?,?)", [(str(i), t - i // 3 * 10) for i in range(75)])
        con.commit()
        con.close()
        seen, before = [], ""
        while True:
            d = self.call("/feed?before=" + before, cookie=ck)[1]
            seen += [p["id"] for p in d["posts"]]
            if not d["more"]:
                break
            before = f"{d['posts'][-1]['created']}-{d['posts'][-1]['id']}"
        self.assertEqual((len(seen), len(set(seen))), (75, 75))

    def test_profile_picture_and_run_details(self):
        ck, lee = self.driver("Sam"), self.driver("Lee")
        a = self.call("/photos?profile=1", JPEG, ck)[1]["id"]
        b = self.call("/photos?profile=1", JPEG, ck)[1]["id"]
        self.assertEqual(self.call("/me", cookie=lee)[1]["faces"], {"2": b})
        self.assertEqual((self.raw(f"/photos/{a}.jpg", cookie=lee)[0], self.raw(f"/photos/{b}.jpg", cookie=lee)[0]), (404, 200))
        self.assertEqual(len(os.listdir(self.data + "/photos")), 1, "the old picture is gone from the drive")
        _, key = self.car(ck)
        rid = self.run_(key, "r", 2, log_text="t_ms,pitch\n0,1\n50,20\n100,30\n")[1]["id"]
        r = self.call(f"/scores/{rid}", cookie=lee)[1]
        self.assertEqual((r["graph"]["a"], r["car_rank"], r["driver"]), ([1, 20, 30], 1, "Sam"))

    def test_jumps_hidden_until_a_car_sends_one(self):
        ck = self.driver("Sam")
        self.assertNotIn("jump", self.call("/me", cookie=ck)[1]["kinds"])
        self.run_(self.car(ck)[1], "j", .5, kind="jump")
        self.assertIn("jump", self.call("/me", cookie=ck)[1]["kinds"])

    def test_pi_tools_can_be_switched_off(self):
        self.start(GARAGE_PI_TOOLS="off")
        self.assertEqual((self.raw("/pi-files/files", cookie=self.admin)[0], self.call("/admin/pi", cookie=self.admin)[0]), (404, 404))

    def test_admin_sees_backup_state(self):
        for _ in range(60):
            b = self.call("/admin", cookie=self.admin)[1]["backup2"]
            if b:
                break
            time.sleep(.05)
        self.assertTrue(b["ok"] and b["same_drive"])

    def test_pages_are_small_and_cached(self):
        st, body, h = self.raw("/", Accept_Encoding="gzip")
        self.assertEqual((st, h["Content-Encoding"]), (200, "gzip"))
        self.assertLess(len(body), 45000)
        st, body, _ = self.raw("/", If_None_Match=h["ETag"])
        self.assertEqual((st, body), (304, b""))
        self.assertEqual((self.raw("/privacy")[0], self.raw("/terms")[0]), (200, 200))

    def test_email_off_hides_it(self):
        self.start(GARAGE_MAIL_OUTBOX="")
        self.assertFalse(self.call("/me")[1]["email_on"])
        self.assertEqual(self.call("/email-code", {"email": "a@b.test"})[0], 400)


if __name__ == "__main__":
    unittest.main()
