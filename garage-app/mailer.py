"""Sends the Garage's emails (sign-in codes, support alerts). Standard library only.

Settings (environment):
  GARAGE_SMTP_HOST, GARAGE_SMTP_PORT (587), GARAGE_SMTP_USER, GARAGE_MAIL_FROM
  GARAGE_SMTP_PASS_FILE   file holding only the password (never put the password in a command)
  GARAGE_MAIL_OUTBOX      testing: write emails to this folder instead of sending them
With none of these set, email is off and the Garage hides everything that needs it.
"""
import os
import re
import smtplib
import ssl
import sys
import threading
import time
from email.message import EmailMessage

HOST = os.environ.get("GARAGE_SMTP_HOST", "")
PORT = int(os.environ.get("GARAGE_SMTP_PORT", "587"))
USER = os.environ.get("GARAGE_SMTP_USER", "")
PASS_FILE = os.environ.get("GARAGE_SMTP_PASS_FILE", "")
FROM = os.environ.get("GARAGE_MAIL_FROM", USER)
OUTBOX = os.environ.get("GARAGE_MAIL_OUTBOX", "")
EMAIL_RE = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[^@\s,;<>\".]{2,}")


def enabled():
    return bool(OUTBOX or (HOST and FROM))


def valid(addr):
    return len(addr) <= 254 and bool(EMAIL_RE.fullmatch(addr))


def _deliver(to, subject, text):
    msg = EmailMessage()
    msg["From"] = f"Pit Brain Garage <{FROM or 'garage@localhost'}>"
    msg["To"] = to
    msg["Subject"] = " ".join(subject.split())
    msg.set_content(text)
    if OUTBOX:
        os.makedirs(OUTBOX, exist_ok=True)
        path = os.path.join(OUTBOX, str(time.time_ns()))
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"To: {to}\nSubject: {msg['Subject']}\n\n{text}")
        os.replace(path, path + ".txt")
        return
    with smtplib.SMTP(HOST, PORT, timeout=20) as s:
        s.starttls(context=ssl.create_default_context())
        if USER:
            with open(PASS_FILE, encoding="utf-8") as f:
                s.login(USER, f.read().strip())
        s.send_message(msg)


def send(to, subject, text):
    """Sends in the background, so a page never waits on the mail server."""
    if not enabled() or not to:
        return

    def run():
        try:
            _deliver(to, subject, text)
        except Exception as e:  # the address stays out of the log
            print("email failed:", type(e).__name__, file=sys.stderr, flush=True)
    threading.Thread(target=run, daemon=True).start()
