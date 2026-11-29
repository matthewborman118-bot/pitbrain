# Pit Brain Garage (test version)

A small phone web app for testers (Matt, Jacob, Dan) that runs on a Raspberry Pi
and keeps everything on the Pi's USB drive. No cloud, no monthly cost.

- `server.py`: the whole server. Python 3 standard library only, nothing to install.
- `static/`: the phone page (feed, my car, leaderboards, me), icons and app manifest.
- `install.sh`: run on the Pi with `sudo ./install.sh`. Mounts the USB drive at
  `/mnt/garage-usb` on every boot (never formats it), installs to `/opt/pit-garage`,
  and runs it as the `pit-garage` service on port 8080.

## What's stored (on the USB drive, `/mnt/garage-usb/garage-data`)
- `garage.db`: members, cars, runs, posts, likes, comments, help requests
- `photos/`: shrunk to ~300 KB on the phone, max 20 per car
- `logs/`: wheelie/ride logs (max 512 KB each), deleted after 90 days; help logs deleted when marked done
- `backups/`: copy of the database every day, last 7 kept
- Uploads stop if the drive has less than 1 GB free. No video is stored, only links.

## Sign-in
No passwords. The first start prints Matt's admin code (also in `FIRST_INVITE.txt`).
Matt makes a one-time code for each tester on the Me tab and shares the link.

## Handy commands on the Pi
    sudo systemctl status pit-garage      # is it running?
    sudo journalctl -u pit-garage -n 50   # recent log
    sudo systemctl restart pit-garage     # restart after an update

## Outside the house (Dan)
Tailscale Funnel gives a free https link without opening the router:
    curl -fsSL https://tailscale.com/install.sh | sh
    sudo tailscale up            # sign in once with a free account
    sudo tailscale funnel --bg 8080
