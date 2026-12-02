#!/usr/bin/env python3
"""Pit Brain Garage status LEDs for the Pi (3 x SK6812 on SPI MOSI = GPIO10, header pin 19).

Standard library only. Runs as the normal user (needs the 'spi' group, no sudo, no /dev/mem).
Asks the Garage (http://127.0.0.1:8090/api/leds) once a second what's going on.

  LED 1  status   green = all good, amber = drive getting full, purple = public link down,
                  red blinking = Garage down or the drive/database broke
  LED 2  uploads  cyan blinks then fades when a car sends a run
  LED 3  records  gold sparkle when someone sets a personal best, takes 1st place, or earns a medal

Brightness / on-off / night hours are set on the Garage Me tab (Matt's controls) and kept on the Pi.
Try it without the Garage:  python3 pit_leds.py test
"""
import fcntl
import json
import math
import os
import signal
import subprocess
import sys
import time
import urllib.request

GARAGE = os.environ.get("GARAGE_URL", "http://127.0.0.1:8090")
SPI_DEV = os.environ.get("LED_SPI", "/dev/spidev0.0")
ORDER = os.environ.get("LED_ORDER", "GRB")        # SK6812 RGB = GRB, SK6812 RGBW = GRBW
N = 3
MAX_LEVEL = 0.35       # 100 % on the slider = 35 % of full power (~20 mA per LED max, easy on the Pi's 5 V)
SPI_HZ = 3_200_000     # 4 SPI bits per LED bit: 0 = 1000, 1 = 1100 (needs a fixed core clock, see README)
CACHE = os.path.expanduser("~/.config/pit-leds.json")
DEFAULTS = {"on": True, "brightness": 40, "night": False, "night_from": "22:00", "night_to": "07:00"}

GREEN, AMBER, PURPLE, RED = (0, 255, 40), (255, 120, 0), (170, 0, 255), (255, 0, 0)
CYAN, GOLD, WHITE = (0, 200, 255), (255, 170, 0), (255, 255, 255)

# ---------- SPI ----------
_TABLE = []
for v in range(256):
    out = 0
    for i in range(7, -1, -1):
        out = (out << 4) | (0b1100 if (v >> i) & 1 else 0b1000)
    _TABLE.append(out.to_bytes(4, "big"))


class Strip:
    def __init__(self):
        self.fd = None
        try:
            self.fd = os.open(SPI_DEV, os.O_WRONLY)
            fcntl.ioctl(self.fd, 0x40016B01, bytes([0]))                 # SPI_IOC_WR_MODE = 0
            fcntl.ioctl(self.fd, 0x40016B03, bytes([8]))                 # SPI_IOC_WR_BITS_PER_WORD = 8
            fcntl.ioctl(self.fd, 0x40046B04, SPI_HZ.to_bytes(4, "little"))  # SPI_IOC_WR_MAX_SPEED_HZ
        except OSError as e:
            print(f"LEDs: can't open {SPI_DEV} ({e}). SPI off or user not in 'spi' group - LEDs disabled.", flush=True)
            self.fd = None

    def show(self, pixels):
        if self.fd is None:
            return
        buf = bytearray(4)                       # MOSI low before the first bit
        for r, g, b in pixels:
            ch = {"R": r, "G": g, "B": b, "W": 0}
            for c in ORDER:
                buf += _TABLE[ch[c]]
        buf += bytes(48)                         # > 80 us low = latch
        try:
            os.write(self.fd, buf)
        except OSError as e:
            print("LEDs: write failed:", e, flush=True)


# ---------- helpers ----------
def load_cache():
    try:
        with open(CACHE) as f:
            return {**DEFAULTS, **json.load(f)}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def save_cache(s):
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE + ".tmp", "w") as f:
            json.dump(s, f)
        os.replace(CACHE + ".tmp", CACHE)
    except OSError:
        pass


def in_night(s):
    if not s.get("night"):
        return False
    t = time.localtime()
    m = t.tm_hour * 60 + t.tm_min
    a = int(s["night_from"][:2]) * 60 + int(s["night_from"][3:])
    b = int(s["night_to"][:2]) * 60 + int(s["night_to"][3:])
    return (a <= m < b) if a < b else (m >= a or m < b)


def ngrok_up():
    try:
        r = subprocess.run(["systemctl", "--user", "is-active", "pit-garage-ngrok"],
                           capture_output=True, text=True, timeout=5)
        return r.stdout.strip() == "active"
    except Exception:
        return True   # can't tell -> don't cry wolf


def scale(color, k):
    return tuple(min(255, max(1 if c and k > 0 else 0, round(c * k))) if k > 0 else 0 for c in color)


def blend(color, f):
    return tuple(c * max(0.0, min(1.0, f)) for c in color)


# ---------- frames ----------
def frame(t, st):
    """st: status, up_t, rec_t, test_t. Returns 3 colours before brightness."""
    if t - st["test_t"] < 3:                         # test: R, G, B, white on all three
        c = (RED, GREEN, (0, 0, 255), WHITE)[int((t - st["test_t"]) / 0.75) % 4]
        return [c, c, c]
    s = st["status"]
    if s == "down":
        led1 = RED if int(t * 2) % 2 == 0 else (0, 0, 0)
    else:
        led1 = {"ok": GREEN, "low": AMBER, "link": PURPLE}[s]
        led1 = blend(led1, 0.8)                     # status sits a little dimmer than events
    led2 = (0, 0, 0)
    a = t - st["up_t"]
    if 0 <= a < 1.2:
        led2 = CYAN if int(a / 0.2) % 2 == 0 else (0, 0, 0)    # 3 quick blinks
    elif 1.2 <= a < 8:
        led2 = blend(CYAN, 1 - (a - 1.2) / 6.8)               # then fade out
    led3 = (0, 0, 0)
    a = t - st["rec_t"]
    if 0 <= a < 15:
        led3 = blend(WHITE if int(a * 8) % 5 == 0 else GOLD, 0.6 + 0.4 * math.sin(a * 9))   # sparkle
    elif 15 <= a < 75:
        led3 = blend(GOLD, 1 - (a - 15) / 60)                                              # glow fades over a minute
    return [led1, led2, led3]


def main():
    strip = Strip()
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        t0 = time.time()
        st = {"status": "ok", "up_t": t0 + 3, "rec_t": t0 + 4, "test_t": t0}
        while time.time() - t0 < 20:
            t = time.time()
            strip.show([scale(c, MAX_LEVEL * 0.4) for c in frame(t, st)])
            time.sleep(0.04)
        strip.show([(0, 0, 0)] * N)
        return

    def stop(*_):
        strip.show([(0, 0, 0)] * N)
        sys.exit(0)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    settings = load_cache()
    st = {"status": "ok", "up_t": -1e9, "rec_t": -1e9, "test_t": -1e9}
    seen = None          # last event times from the Garage (first answer only sets the baseline)
    next_poll = next_link = next_rewrite = 0
    link_ok = True
    last = None
    while True:
        t = time.time()
        if t >= next_link:
            link_ok, next_link = ngrok_up(), t + 30
        if t >= next_poll:
            next_poll = t + 1
            try:
                with urllib.request.urlopen(GARAGE + "/api/leds", timeout=3) as r:
                    d = json.load(r)
                if d["settings"] != settings:
                    settings = d["settings"]
                    save_cache(settings)
                ev = d["events"]
                if seen is not None:
                    for key, slot in (("upload", "up_t"), ("record", "rec_t"), ("test", "test_t")):
                        if ev.get(key, 0) > seen.get(key, 0):
                            st[slot] = t
                    if ev.get("test", 0) > seen.get("test", 0):   # after the colour test, show both effects
                        st["up_t"], st["rec_t"] = t + 3, t + 4
                seen = ev
                st["status"] = "low" if d.get("disk") == "low" else ("ok" if link_ok else "link")
            except Exception:
                st["status"] = "down"
        testing = t - st["test_t"] < 12
        if (not settings.get("on") or in_night(settings)) and not testing:
            pixels = [(0, 0, 0)] * N
        else:
            # linear slider (the old squared curve made 40 % about 1/18 power: status green looked off)
            k = MAX_LEVEL * max(1, min(100, int(settings.get("brightness", 40)))) / 100
            pixels = [scale(c, k) for c in frame(t, st)]
        if pixels != last or t >= next_rewrite:
            strip.show(pixels)
            last, next_rewrite = pixels, t + 5
        busy = testing or t - st["up_t"] < 8 or t - st["rec_t"] < 75 or st["status"] == "down"
        time.sleep(0.04 if busy else 0.25)


if __name__ == "__main__":
    main()
