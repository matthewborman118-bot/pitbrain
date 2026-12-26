# Pit Brain Garage (test version)

A small phone web app for testers (Matt, Jacob, Dan) that runs on a Raspberry Pi
and keeps everything on the Pi's USB drive. No cloud, no monthly cost.

- `server.py`: the whole server. Python 3 standard library only, nothing to install.
- `mailer.py`, `backup.py`, `push.py`: emails, the second backup, phone notifications (needs `openssl` and an https address).
- `demo_data.py`: fills an EMPTY folder with made-up drivers for a test copy.
- `static/`: the phone page (feed, my car, leaderboards, me), icons and app manifest.
- `install.sh`: for Matt's Pi "networkpi". `./install.sh check` only looks; `./install.sh install`
  installs. No sudo. Data goes in ONE folder on the Media drive (`/srv/storage/media/PitBrainGarage`,
  found by UUID), code in `~/pit-garage`, user service `pit-garage` on port 8090.
  The server refuses to start unless the Media drive (by UUID) is mounted.

## What's stored (`/srv/storage/media/PitBrainGarage`)
- `garage.db`: members, cars, runs, posts, likes, comments, help requests
- `photos/`: shrunk to ~300 KB on the phone, max 20 per car
- `logs/`: wheelie/ride logs (max 512 KB each), deleted after 90 days; help logs deleted when marked done
- `backups/`: copy of the database every day, last 7 kept
- Uploads stop if the Media drive gets under ~12 GB free or the Garage folder passes 5 GB. No video is stored, only links.

## Sign-in
- New drivers use a one-time Garage code (Me tab > Invite a driver), then add their email.
- After that, or on a new phone, they sign in with a 6-digit code sent to that email.
- "Get a code" on the Me tab signs in another device (works for 24 hours). On the Pi: `python3 ~/pit-garage/add-device-code.py Matt`.
- Locked out with no email: the admin opens Me > Drivers > Let back in and sends them a one-time code.
- Each phone has its own sign-in, so "Sign out" and "Sign out everywhere" really end it.
- The first start prints Matt's admin code (also in `FIRST_INVITE.txt`).

## Settings (environment of the service)
| Name | What it does |
|---|---|
| `GARAGE_PUBLIC_URL` | The address cars and emails use, e.g. `https://garage.example.com` |
| `GARAGE_SMTP_HOST`, `_PORT`, `_USER`, `GARAGE_SMTP_PASS_FILE`, `GARAGE_MAIL_FROM` | Email. The password lives in its own file. Without these, email sign-in is hidden. If only the password file is missing, the admin can turn email on from the Me tab |
| `GARAGE_SUPPORT_EMAIL` | Gets an alert for each support request |
| `GARAGE_PI_TOOLS=off` | Hides the Pi health card and files page (use this anywhere but Matt's Pi) |
| `GARAGE_BACKUP2` | An existing folder on ANOTHER drive: daily copy of the database and photos |

## Second backup
    python3 backup.py check BACKUP_FOLDER                # practice restore, changes nothing
    python3 backup.py restore BACKUP_FOLDER NEW_FOLDER   # then start the server with GARAGE_DATA=NEW_FOLDER

## Tests
    python3 test_garage.py      # throwaway folder, made-up drivers, a few seconds

## Handy commands on the Pi
    systemctl --user status pit-garage      # is it running?
    journalctl --user -u pit-garage -n 50   # recent log
    systemctl --user restart pit-garage     # restart after an update

## Outside the house (Dan)
Private only, no port forwarding, nothing public. Dan installs the Tailscale app and Matt
shares just this Pi with him from the Tailscale admin page (Share). Dan then opens
http://100.82.37.74:8090 from anywhere.
