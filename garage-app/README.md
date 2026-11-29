# Pit Brain Garage (test version)

A small phone web app for testers (Matt, Jacob, Dan) that runs on a Raspberry Pi
and keeps everything on the Pi's USB drive. No cloud, no monthly cost.

- `server.py`: the whole server. Python 3 standard library only, nothing to install.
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
Signing in on a new phone or a new link: Me tab > "Get a code", or on the Pi `python3 ~/pit-garage/add-device-code.py Matt`.
No passwords. The first start prints Matt's admin code (also in `FIRST_INVITE.txt`).
Matt makes a one-time code for each tester on the Me tab and shares the link.

## Handy commands on the Pi
    systemctl --user status pit-garage      # is it running?
    journalctl --user -u pit-garage -n 50   # recent log
    systemctl --user restart pit-garage     # restart after an update

## Outside the house (Dan)
Private only, no port forwarding, nothing public. Dan installs the Tailscale app and Matt
shares just this Pi with him from the Tailscale admin page (Share). Dan then opens
http://100.82.37.74:8090 from anywhere.
