"""Phone notifications (Web Push) with the standard library plus the `openssl` program.

The push itself carries no text: it only wakes the Garage on the phone, which then asks the Garage what is
new. So Apple's and Google's servers never see a message, and nothing has to be encrypted here.
The signing key is made once and stays in the data folder (push-key.pem). Losing it only means people have to
switch notifications on again.
"""
import base64
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

# the only places a browser's push address can point to, so nobody can aim the Garage at another machine
HOSTS = ("fcm.googleapis.com", "web.push.apple.com", ".push.apple.com", ".push.services.mozilla.com", ".notify.windows.com")
TEST_HOST = os.environ.get("GARAGE_PUSH_TEST_HOST", "")   # tests only
CONTACT = os.environ.get("GARAGE_SUPPORT_EMAIL", "") or "pitbrain.rc@gmail.com"
_key = None
_public = ""


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _openssl(*args, data=None):
    return subprocess.run(["openssl", *args], input=data, capture_output=True, check=True, timeout=15).stdout


def setup(folder):
    """Returns the public key phones need, or "" when this machine can't do notifications."""
    global _key, _public
    path = os.path.join(folder, "push-key.pem")
    try:
        if not os.path.exists(path):
            pem = _openssl("ecparam", "-name", "prime256v1", "-genkey", "-noout")
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(pem)
        _public = _b64(_openssl("ec", "-in", path, "-pubout", "-outform", "DER")[-65:])
        _key = path
    except (OSError, subprocess.SubprocessError) as e:
        print("notifications are off:", type(e).__name__, file=sys.stderr, flush=True)
    return _public


def allowed(url):
    if TEST_HOST and url.startswith(TEST_HOST):
        return True
    u = urlparse(url)
    host = u.hostname or ""
    return (u.scheme == "https" and u.port in (None, 443) and not u.username and len(url) < 1000
            and any(host == h or (h[0] == "." and host.endswith(h)) for h in HOSTS))


def _raw_signature(der):
    """openssl gives ASN.1; the web wants the two 32-byte numbers side by side."""
    out, i = b"", 2
    for _ in range(2):
        n = der[i + 1]
        out += der[i + 2:i + 2 + n].lstrip(b"\0").rjust(32, b"\0")
        i += 2 + n
    return out


def token(url):
    u = urlparse(url)
    head = _b64(json.dumps({"typ": "JWT", "alg": "ES256"}).encode())
    body = _b64(json.dumps({"aud": f"{u.scheme}://{u.netloc}", "exp": int(time.time()) + 12 * 3600, "sub": "mailto:" + CONTACT}).encode())
    signed = f"{head}.{body}"
    return signed + "." + _b64(_raw_signature(_openssl("dgst", "-sha256", "-sign", _key, data=signed.encode())))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


_open = urllib.request.build_opener(_NoRedirect).open


def send(urls, gone):
    """Wakes these phones in the background. gone(url) is called for phones that no longer want it."""
    if not _key or not urls:
        return

    def run():
        for url in urls:
            try:
                r = urllib.request.Request(url, data=b"", method="POST", headers={
                    "TTL": "86400", "Urgency": "normal", "Authorization": f"vapid t={token(url)}, k={_public}"})
                _open(r, timeout=15).close()
            except urllib.error.HTTPError as e:
                if e.code in (404, 410):
                    gone(url)
                else:
                    print("notification refused:", e.code, file=sys.stderr, flush=True)
            except (OSError, subprocess.SubprocessError) as e:
                print("notification failed:", type(e).__name__, file=sys.stderr, flush=True)
    threading.Thread(target=run, daemon=True).start()
