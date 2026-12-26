# networkpi status lights (3 x SK6812)

Wiring: see `networkpi_status_leds_wiring.png`. 5 V pin 2 (or 4) -> LED 5V (if they flicker: Mini-360 at 4.6-4.8 V off the 12 V), GND pin 20, data pin 19 (GPIO10, SPI MOSI) -> 330 ohm -> DIN.

| Light | Means |
|---|---|
| 1 status | green = all good, amber = Media drive getting full, purple = public link (ngrok) down, red blinking = Garage down / drive or database broken |
| 2 uploads | cyan blinks then fades when a car sends a run |
| 3 records | gold sparkle for a personal best, 1st place or new medal, then a glow that fades over a minute |

Controls: Garage > Me > Matt's controls > "Pi status lights" (on/off, brightness, off at night, Test lights).
Slider 100 % = 35 % of full LED power (keeps current under ~60 mA). Lights off = fully off.

## One-time Pi setup (Matt types these; they need sudo)
```
sudo raspi-config nonint do_spi 0                 # turn SPI on
echo core_freq_min=400 | sudo tee -a /boot/firmware/config.txt   # keeps the SPI clock steady (Pi 3 changes it otherwise)
groups | grep -q spi || sudo usermod -aG spi networkpi
sudo reboot
```

## Install (no sudo)
```
mkdir -p ~/pit-garage/leds && cp leds/pit_leds.py ~/pit-garage/leds/
cp leds/pit-leds.service ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now pit-leds
python3 ~/pit-garage/leds/pit_leds.py test   # (stop the service first) 20 s demo
```
Service is set for RGBW (Matt's car LEDs). Plain RGB: change LED_ORDER to GRB.

# Files page away from home
`/pi-files/...` on the Garage passes through to the Pi's own dashboard (:8765), only for an admin Garage sign-in
(everyone else gets "Not found"). No new ports; it rides the existing ngrok link. Links in its pages get a
`/pi-files` prefix and a "Garage" bar on top. Uploads/downloads stream (no big files in memory).
Trade-offs: the Garage admin sign-in becomes the key to the Pi's files from anywhere; ngrok free data is limited,
so big movies away from home can use it up and take the Garage link down until it resets.
