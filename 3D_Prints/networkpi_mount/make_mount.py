"""networkpi TV-back mount (Matt 12-01): flat plate, Pi 3B+ screws on, two leaning arms hold a fan aimed at the CPU,
zip-tie slot pairs, glue tab under the power plug, raised info text + Pit Brain gear-and-bolt logo.
Units mm. Board frame: x = 0 at the SD-card edge -> 85 at the USB/Ethernet edge, y = 0 at the HDMI/power edge -> 56 at GPIO,
z = 0 at the plate bottom (plate prints flat, this face on the bed)."""
import os, sys, math, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from manifold3d import Manifold, CrossSection, FillRule, JoinType
from lid_art import text, rect, circle
from logos import logo_bolt_small

FAN = float(os.environ.get("FAN", 30))          # fan size (30 or 40)
FAN_T = float(os.environ.get("FAN_T", 10))      # fan thickness
HOLE_P = {30: 24.0, 40: 32.0, 25: 20.0}.get(int(FAN), FAN - 6)
PT = 3.0                                        # plate thickness
SO_H, SO_D, SO_PILOT = 5.0, 6.0, 2.2            # standoffs for M2.5 screws (self-tap into plastic)
BOARD_T = 1.4
BZ0 = PT + SO_H; BZ1 = BZ0 + BOARD_T             # board bottom / top
HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]
CPU = (30.0, 30.0)                              # BCM2837B0 centre (approx.)
FAN_Y = 30.0                                    # fan centred on the CPU row
FIN_T, FIN_W = 6.0, 7.0                          # arm thickness (y) and bar width (behind the fan)
FC = (-5.0, PT + 6.0)                            # fan front lower edge: left of the SD card, low
RAISE = 0.6                                      # raised text/logo height

def unit(a):
    return np.array([math.cos(a), math.sin(a)]), np.array([math.sin(a), -math.cos(a)])   # u along fan (up-right), n = blow dir

def aim_x(a):
    u, n = unit(a)
    bl = np.array(FC) - FAN_T * n                # back lower edge
    cf = np.array(FC) + FAN / 2 * u               # front centre
    t = (cf[1] - BZ1) / -n[1]
    return cf[0] + t * n[0]

lo, hi = math.radians(40), math.radians(85)      # solve tilt so the fan axis lands on the CPU
for _ in range(60):
    m = (lo + hi) / 2
    if aim_x(m) > CPU[0]: hi = m
    else: lo = m
ALPHA = (lo + hi) / 2
U, N = unit(ALPHA)
BL = np.array(FC) - FAN_T * N                    # back lower edge of the fan (x, z)

def xz_prism(pts, y0, y1):
    """polygon in (x, z) extruded from y0 to y1"""
    cs = CrossSection([[(float(x), float(z)) for x, z in pts]], FillRule.NonZero)
    if cs.area() < 0: cs = CrossSection([[(float(x), float(z)) for x, z in pts[::-1]]], FillRule.NonZero)
    m = Manifold.extrude(cs, y1 - y0).rotate([90, 0, 0])      # (x, v, h) -> (x, -h, v)
    return m.translate([0, y1, 0])

def fin_poly():
    s0 = (BL[1] - PT) / U[1]
    p1 = BL - s0 * U                               # back line meets plate top
    p2 = BL + (FAN + 0.5) * U                       # top of the fan's back edge
    p3 = p2 - FIN_W * N
    p4 = p1 - FIN_W * N
    p5 = np.array([p4[0] - (p4[1] - PT) / math.tan(ALPHA), PT])
    return [p1 - np.array([0, 0.01]), p2, p3, p4, p5]

FINP = fin_poly()
X_MIN = min(p[0] for p in FINP) - 3.0
X_MAX = 85.0
BAND = 47.0
Y_MIN, Y_MAX = 0.0, 56.0 + BAND
LEFT_EXT = X_MIN

def plate_outline():
    return CrossSection.square([X_MAX - X_MIN - 6, Y_MAX - Y_MIN - 6]).translate([X_MIN + 3, Y_MIN + 3]).offset(3, JoinType.Round, circular_segments=32)

def slot(cx, cy, w=5.6, h=2.6, ang=0):
    return CrossSection.square([w - h, h]).translate([-(w - h) / 2, -h / 2]).offset(0, JoinType.Round) \
        .rotate(ang).translate([cx, cy]) + circle(h / 2, cx + (w - h) / 2 * math.cos(math.radians(ang)), cy + (w - h) / 2 * math.sin(math.radians(ang))) \
        + circle(h / 2, cx - (w - h) / 2 * math.cos(math.radians(ang)), cy - (w - h) / 2 * math.sin(math.radians(ang)))

def tie_pair(cx, cy, horiz=True, gap=9.0):
    if horiz:
        return slot(cx - gap / 2, cy, ang=90) + slot(cx + gap / 2, cy, ang=90)
    return slot(cx, cy - gap / 2) + slot(cx, cy + gap / 2)

TIES = [(X_MIN + 8, Y_MAX - 8, True), (X_MAX - 8, Y_MAX - 8, True), (X_MIN + 7.5, 7.5, False), (75.0, 12.0, True)]

def vents():
    cs = CrossSection()
    for i in range(6):                              # long slots under the board, clear of the standoffs
        x = 11.0 + i * 8.0
        cs = cs + slot(x, 28.0, w=34.0, h=3.6, ang=90)
    return cs

def info_art():
    """raised text + logo in the band above the GPIO edge (Matt's info card, 12-01)"""
    g, b = logo_bolt_small(15.0)
    cs = (g - b).translate([X_MIN + 24.5, Y_MAX - 11.0])
    title = text("networkpi", 9.0, 0, 0, width=44.0)
    tb = title.bounds()
    cs = cs + title.translate([X_MIN + 35 + (tb[2] - tb[0]) / 2, Y_MAX - 9.0])
    cs = cs + text("PIT BRAIN", 3.0, 0, 0, width=15.0).translate([X_MAX - 26.0, Y_MAX - 9.0])
    lines = ["Home 192.168.12.162   Away (Tailscale) 100.82.37.74",
             "SSH networkpi@192.168.12.162      Kodi on HDMI",
             "Dashboard :8765   /files   /gallery   /library",
             "Pi-hole 192.168.12.162/admin    Garage :8090",
             "Shares \\\\192.168.12.162\\Media   \\Matt   \\Backup",
             "stem-stillness-theatrics.ngrok-free.dev"]
    x0, maxw = X_MIN + 5.0, X_MAX - X_MIN - 10.0
    yy = Y_MAX - 21.0
    for s in lines:
        t = text(s, 3.3, 0, 0)
        bb = t.bounds()
        if bb[2] - bb[0] > maxw:
            k = maxw / (bb[2] - bb[0]); t = t.scale([k, k]); bb = t.bounds()
        cs = cs + t.translate([x0 + (bb[2] - bb[0]) / 2, yy])
        yy -= 4.7
    return cs

def build():
    plate = Manifold.extrude(plate_outline() - vents() - sum((tie_pair(x, y, h) for x, y, h in TIES), CrossSection()), PT)
    # standoffs
    for x, y in HOLES:
        plate = plate + Manifold.cylinder(SO_H + 0.01, SO_D / 2, SO_D / 2, 40).translate([x, y, PT - 0.01])
    for x, y in HOLES:
        plate = plate - Manifold.cylinder(PT + SO_H + 2, SO_PILOT / 2, SO_PILOT / 2, 24).translate([x, y, -1])
    # fan arms
    for yc in (FAN_Y - HOLE_P / 2, FAN_Y + HOLE_P / 2):
        plate = plate + xz_prism(FINP, yc - FIN_T / 2, yc + FIN_T / 2)
    # fan screw pilots (into the arms, along the fan axis)
    inset = (FAN - HOLE_P) / 2
    for s in (inset, FAN - inset):
        p = BL + s * U
        for yc in (FAN_Y - HOLE_P / 2, FAN_Y + HOLE_P / 2):
            c = Manifold.cylinder(12, 1.3, 1.3, 20).rotate([0, -math.degrees(ALPHA), 0])
            plate = plate - c.translate([p[0] + N[0] * 1.0, yc, p[1] + N[1] * 1.0])
    # glue tab under the power plug (micro-USB at x 10.6 on the HDMI edge)
    tab_top = BZ1 + 1.3 - 3.6 - 0.6
    tab = Manifold.cube([12.0, 11.0, tab_top]).translate([10.6 - 6.0, -10.0, 0])
    tab = tab - Manifold.cube([8.0, 6.0, 0.7]).translate([10.6 - 4.0, -8.5, tab_top - 0.6])  # glue pocket
    plate = plate + tab
    art = Manifold.extrude(info_art(), RAISE).translate([0, 0, PT - 0.01])
    return plate, art

def fan_model():
    M = np.array([[U[0], 0, N[0], BL[0]], [0, 1, 0, FAN_Y - FAN / 2], [U[1], 0, N[1], BL[1]]])
    body = Manifold.cube([FAN, FAN, FAN_T]) - Manifold.cylinder(FAN_T + 2, FAN * 0.45, FAN * 0.45, 48).translate([FAN / 2, FAN / 2, -1])
    hub = Manifold.cylinder(FAN_T, FAN * 0.17, FAN * 0.17, 32).translate([FAN / 2, FAN / 2, 0])
    return (body + hub).transform(M)

def pi_model():
    b = Manifold.cube([85, 56, BOARD_T]).translate([0, 0, BZ0])
    for x, y in HOLES: b = b - Manifold.cylinder(5, 1.4, 1.4, 20).translate([x, y, BZ0 - 1])
    parts = {"board": b}
    z = BZ1
    parts["usb"] = (Manifold.cube([17.5, 13.3, 15.6]).translate([69.5, 21.5 - 6.5, z]) + Manifold.cube([17.5, 13.3, 15.6]).translate([69.5, 39.0 - 6.5, z])
                    + Manifold.cube([21.5, 16.0, 13.5]).translate([66.0, 2.5, z]))
    parts["ports"] = (Manifold.cube([15.0, 11.5, 6.5]).translate([32 - 7.5, -1.0, z]) + Manifold.cube([8.0, 5.6, 3.0]).translate([10.6 - 4.0, -1.0, z])
                      + Manifold.cube([7.0, 12.5, 6.0]).translate([53.5 - 3.5, -1.0, z]))
    parts["gpio"] = Manifold.cube([51.0, 5.0, 8.5]).translate([7.1, 50.0, z])
    parts["cpu"] = Manifold.cube([14.0, 14.0, 1.4]).translate([CPU[0] - 7, CPU[1] - 7, z])
    parts["sd"] = Manifold.cube([15.0, 11.0, 1.0]).translate([-2.5, 22.5, BZ0 - 1.2])
    return parts

if __name__ == "__main__":
    plate, art = build()
    print("tilt %.1f deg, aim x %.1f" % (math.degrees(ALPHA), aim_x(ALPHA)))
    b = (plate + art).bounding_box()
    print("size mm", [round(v, 1) for v in b], "in", round((b[3] - b[0]) / 25.4, 2), round((b[4] - b[1]) / 25.4, 2), round((b[5] - b[2]) / 25.4, 2))
    print("volume cm3", round((plate + art).volume() / 1000, 1))
