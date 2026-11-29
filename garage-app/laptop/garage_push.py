"""Send saved wheelies (ECX) and race-laptop drive time (any car, e.g. WL989) to the Pit Brain Garage (2026-11-29).

No buttons: wheelie_pull.py already copies every saved wheelie from the car to
~/smart-ecx/wheelie_logs/<date>/car<N>-<wheelie>.csv when the car is home on Race.
This runs after it (garage-push.timer, every 5 minutes) and uploads any new ones to the
Garage over the home Wi-Fi. It never changes or deletes the wheelie files.

Config (NOT in git): ~/smart-ecx/garage.json
    {"url": "http://192.168.12.162:8090", "cars": {"1": "<car key from make-car-key.py>"}}
Remembers what it sent in ~/smart-ecx/garage_sent.json, so nothing is counted twice
(the Garage also refuses duplicates by run id).
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

HOME = os.path.expanduser('~/smart-ecx')
LOGS = os.path.join(HOME, 'wheelie_logs')
CONFIG = os.path.join(HOME, 'garage.json')
SENT = os.path.join(HOME, 'garage_sent.json')
MIN_TOP_DEG = 20     # nose must really come up, not a bump while driving
MIN_SECS = 0.3
QUIET_AFTER_S = 86400  # older files are back-filled without feed posts
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def header_values(text):
    first = text.split('\n', 1)[0]
    out = {}
    for key in ('secs', 'top', 'bat', 'from_rest', 'angle'):
        m = re.search(r'\b' + key + r' (-?[\d.]+)', first)
        if m:
            out[key] = float(m.group(1))
    m = re.search(r'\bfw (\S+)', first)
    if m:
        out['fw'] = m.group(1)
    return out


def post(url, key, body):
    req = urllib.request.Request(url + '/api/car-upload', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'X-Car-Key': key})
    with opener.open(req, timeout=15) as r:
        return json.loads(r.read() or b'{}')


LAPS = os.path.join(HOME, 'garage_laps.jsonl')
SESSION_GAP_S = 600  # 10 minutes without a lap ends a driving session


def push_drive_sessions(url, keys, sent):
    """Race-laptop laps (any car) -> one "drive time" run per driving session, sent once the
    session is over. Returns how many sessions were handled."""
    try:
        laps = [json.loads(l) for l in open(LAPS) if l.strip()]
    except (OSError, ValueError):
        return 0
    by_car = {}
    for lap in laps:
        if str(lap.get('car')) in keys and lap.get('secs'):
            by_car.setdefault(str(lap['car']), []).append(lap)
    handled = 0
    for car, items in by_car.items():
        items.sort(key=lambda l: l['at'])
        sessions, cur = [], []
        for lap in items:
            if cur and lap['at'] - cur[-1]['at'] > SESSION_GAP_S:
                sessions.append(cur)
                cur = []
            cur.append(lap)
        if cur and time.time() - cur[-1]['at'] > SESSION_GAP_S:
            sessions.append(cur)  # the last session only once it has finished
        for ses in sessions:
            run_id = f"car{car}-drive-{ses[0]['at']}"
            if run_id in sent:
                continue
            minutes = sum(l['secs'] for l in ses) / 60
            if minutes >= 0.5:
                best = min(l['secs'] for l in ses)
                tracks = sorted({l.get('track') or '' for l in ses} - {''})
                note = f"{len(ses)} laps" + (f" on {', '.join(tracks)}" if tracks else '') + f" · best lap {best:.1f} s"
                body = {'kind': 'drive', 'run_id': run_id, 'value': round(minutes, 1), 'when': ses[-1]['at'],
                        'note': note, 'quiet': time.time() - ses[-1]['at'] > QUIET_AFTER_S}
                try:
                    post(url, keys[car], body)
                except urllib.error.HTTPError as exc:
                    print(f'{run_id}: Garage refused it ({exc.code}); skipping', flush=True)
                except (urllib.error.URLError, OSError, ValueError) as exc:
                    print(f'{run_id}: not sent ({exc}); will retry', flush=True)
                    return handled
            sent.add(run_id)
            handled += 1
    return handled


def main():
    try:
        cfg = json.load(open(CONFIG))
    except (OSError, ValueError):
        return  # not set up on this laptop
    url, keys = cfg['url'].rstrip('/'), cfg.get('cars', {})
    try:
        sent = set(json.load(open(SENT)))
    except (OSError, ValueError):
        sent = set()
    files = []
    for day in sorted(os.listdir(LOGS)) if os.path.isdir(LOGS) else []:
        folder = os.path.join(LOGS, day)
        if not re.fullmatch(r'\d{4}-\d\d-\d\d', day) or not os.path.isdir(folder):
            continue
        for f in sorted(os.listdir(folder)):
            m = re.fullmatch(r'car(\d+)-(\d+)\.csv', f)
            if m and m.group(1) in keys and f not in sent:
                files.append((int(m.group(2)), m.group(1), os.path.join(folder, f), f))
    files.sort()  # oldest wheelie first, so personal bests come out in order
    done = 0
    for n, car, path, name in files:
        try:
            text = open(path, encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        v = header_values(text)
        secs, top = v.get('secs', 0), v.get('top', 0)
        if secs >= MIN_SECS and top >= MIN_TOP_DEG:
            when = int(os.path.getmtime(path))
            bits = [f'topped {top:.0f}°']
            if v.get('bat'):
                bits.append(f"{v['bat']:.1f} V")
            if v.get('from_rest'):
                bits.append('from a stop')
            body = {'kind': 'wheelie', 'run_id': f'car{car}-wheelie-{n}', 'value': round(secs, 1),
                    'when': when, 'note': ' · '.join(bits), 'log_text': text[:500000],
                    'quiet': time.time() - when > QUIET_AFTER_S}
            try:
                post(url, keys[car], body)
            except urllib.error.HTTPError as exc:
                print(f'{name}: Garage refused it ({exc.code}); skipping', flush=True)  # never blocks newer runs
            except (urllib.error.URLError, OSError, ValueError) as exc:
                print(f'{name}: not sent ({exc}); will retry', flush=True)
                break  # Garage away: try again next run, keep order
        sent.add(name)  # too-small wheelies are marked done too, never sent
        done += 1
    done += push_drive_sessions(url, keys, sent)
    if done:
        with open(SENT + '.part', 'w') as f:
            json.dump(sorted(sent), f)
        os.replace(SENT + '.part', SENT)
        print(f'checked {done} wheelie file(s)', flush=True)


if __name__ == '__main__':
    main()
