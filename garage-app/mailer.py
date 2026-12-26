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
    return bool(OUTBOX or (HOST and FROM and (not PASS_FILE or os.path.exists(PASS_FILE))))


def waiting():
    """Everything is set except the password: the admin can type it in on the Me tab."""
    return bool(HOST and FROM and PASS_FILE and not os.path.exists(PASS_FILE))


def save_password(text):
    """Keeps the password in its own private file, only if the mail account accepts it. Returns the problem, or None."""
    part = PASS_FILE + ".new"
    try:
        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        problem = test(FROM, part)
        if not problem:
            os.replace(part, PASS_FILE)
        return problem
    finally:
        if os.path.exists(part):
            os.remove(part)


def valid(addr):
    return len(addr) <= 254 and bool(EMAIL_RE.fullmatch(addr))


def _deliver(to, subject, text, pass_file=None):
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
            with open(pass_file or PASS_FILE, encoding="utf-8") as f:
                s.login(USER, f.read().strip())
        s.send_message(msg)


def test(to, pass_file=None):
    """Sends one email right now. Returns what went wrong in plain words, or None."""
    try:
        _deliver(to, "Your Garage can send email", "This is a test. Drivers can now get back in with their email.\n", pass_file)
    except smtplib.SMTPAuthenticationError:
        return "The mail account said no to the password. Make a new app password and try again."
    except FileNotFoundError:
        return "The password file isn't there yet."
    except Exception as e:
        print("email test failed:", type(e).__name__, file=sys.stderr, flush=True)
        return "Couldn't reach the mail account (" + type(e).__name__ + ")."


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
