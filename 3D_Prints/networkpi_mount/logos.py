"""Logo ideas, each fits in a ~20 mm circle centred at (0,0). All bold strokes (>= 1 mm) so they engrave."""
import math
from manifold3d import CrossSection, FillRule, JoinType
from lid_art import rect, circle, ring, poly, text

def rot_rect(w, h, ang, cu, cv):
    return CrossSection.square([w, h]).translate([-w / 2, -h / 2]).rotate(ang).translate([cu, cv])

def teeth(n, r, w, h, cu=0, cv=0):
    cs = CrossSection()
    for t in range(n):
        a = 360 * t / n
        cs = cs + rot_rect(h, w, a, cu + (r + h / 2 - 0.2) * math.cos(math.radians(a)),
                           cv + (r + h / 2 - 0.2) * math.sin(math.radians(a)))
    return cs

def arc_band(cx, cy, R, w, a0, a1, n=60):
    out = [(cx + (R + w / 2) * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
            cy + (R + w / 2) * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    inn = [(cx + (R - w / 2) * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
            cy + (R - w / 2) * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n, -1, -1)]
    pts = out + inn
    a = sum(pts[i][0] * pts[i - 1][1] - pts[i - 1][0] * pts[i][1] for i in range(len(pts)))
    return poly(pts if a < 0 else pts[::-1]) if False else CrossSection([pts], FillRule.NonZero)

def lens(w, h):
    """eye / almond shape w wide, h tall (intersection of two circles)."""
    R = (w * w / 4 + h * h / 4) / h
    return circle(R, 0, h / 2 - R) ^ circle(R, 0, R - h / 2)

# 1) THE WATCHFUL WHEEL: a knobby tyre whose hub is an eye (the car that sees the track)
def logo_eye_wheel():
    cs = ring(9.0, 6.9, 0, 0) + teeth(16, 8.9, 1.6, 1.4)
    eye = lens(11.0, 6.6) - lens(8.8, 4.6)
    iris = circle(2.4, 0, 0) - circle(1.0, 0, 0)
    return cs + eye + iris

# 2) CIRCUIT STEERING WHEEL: rim + hub, spokes are circuit traces ending in solder pads
def logo_circuit_wheel():
    cs = ring(9.8, 8.3, 0, 0) + ring(3.2, 1.4, 0, 0)
    cs = cs + rot_rect(5.4, 1.4, 0, -5.8, 0) + rot_rect(5.4, 1.4, 0, 5.8, 0)
    cs = cs + rect(-0.7, -8.6, 0.7, -3.0)
    for s in (-1, 1):                      # traces leaving the rim, ending in pads
        x0, y0 = s * 6.9, 6.9
        x1, y1 = s * 9.9, 9.9
        cs = cs + rot_rect(4.6, 1.2, 45 * s, (x0 + x1) / 2, (y0 + y1) / 2)
        cs = cs + rect(min(x1, x1 + s * 3.0), y1 - 0.6, max(x1, x1 + s * 3.0), y1 + 0.6)
        cs = cs + ring(1.4, 0.55, x1 + s * 3.6, y1)
    cs = cs + rect(-0.6, 9.5, 0.6, 12.0) + ring(1.4, 0.55, 0, 12.8)
    return cs

# 3) S-TRACK SHIELD: a shield with an S made of race track (S for Smart, it's a racing line)
def logo_s_track():
    sh_out = [(0, -11.5), (8.6, -6.2), (9.2, 6.5), (0, 10.2), (-9.2, 6.5), (-8.6, -6.2)]
    sh_in = [(0, -9.9), (7.3, -5.4), (7.8, 5.6), (0, 8.7), (-7.8, 5.6), (-7.3, -5.4)]
    cs = CrossSection([sh_out], FillRule.NonZero) - CrossSection([sh_in], FillRule.NonZero)
    r, w = 2.9, 2.6
    road = arc_band(0, r - 0.4, r, w, 20, 270) + arc_band(0, -r - 0.4, r, w, 90, -160)
    road = road + rect(-0.6, -0.4 - w / 2, 0.6, -0.4 + w / 2)
    dashes = CrossSection()
    for a in (60, 130, 200):
        dashes = dashes + rot_rect(0.7, 1.4, a, r * math.cos(math.radians(a)), r - 0.4 + r * math.sin(math.radians(a)))
    for a in (-10, -80, -150):
        dashes = dashes + rot_rect(0.7, 1.4, a, r * math.cos(math.radians(a)), -r - 0.4 + r * math.sin(math.radians(a)))
    return cs + (road - dashes)

# 4) BRAIN CHIP: a chip with pins, a lightning bolt across it (smart + fast)
def logo_chip_bolt():
    cs = CrossSection.square([13, 13]).translate([-6.5, -6.5]).offset(1.0, JoinType.Round)
    cs = cs - CrossSection.square([11.4, 11.4]).translate([-5.7, -5.7]).offset(0.4, JoinType.Round)
    for i in range(4):
        p = -4.5 + 3.0 * i
        cs = cs + rect(p - 0.65, 7.3, p + 0.65, 9.8) + rect(p - 0.65, -9.8, p + 0.65, -7.3)
        cs = cs + rect(7.3, p - 0.65, 9.8, p + 0.65) + rect(-9.8, p - 0.65, -7.3, p + 0.65)
    bolt = [(1.6, 5.6), (-3.4, -0.4), (-0.2, -0.4), (-1.6, -5.6), (3.4, 0.9), (0.2, 0.9)]
    return cs + CrossSection([bolt[::-1]], FillRule.NonZero)

LOGOS = [("1. Watchful Wheel", "a tyre whose hub is an eye:\nthe car that sees the track", logo_eye_wheel),
         ("2. Circuit Wheel", "steering wheel whose spokes\nare circuit traces", logo_circuit_wheel),
         ("3. S-Track Shield", "an S made of race track\ninside a racing shield", logo_s_track),
         ("4. Chip Bolt", "a computer chip with a\nlightning bolt: smart + fast", logo_chip_bolt)]

# ---------------- chip + gear family ----------------
def chip_frame(half=6.5, pins=4, pin_len=2.5, pitch=3.0):
    cs = CrossSection.square([2 * half, 2 * half]).translate([-half, -half]).offset(1.0, JoinType.Round)
    cs = cs - CrossSection.square([2 * half - 1.6, 2 * half - 1.6]).translate([-half + 0.8, -half + 0.8]).offset(0.4, JoinType.Round)
    o = half + 0.8
    for i in range(pins):
        p = -pitch * (pins - 1) / 2 + pitch * i
        cs = cs + rect(p - 0.65, o, p + 0.65, o + pin_len) + rect(p - 0.65, -o - pin_len, p + 0.65, -o)
        cs = cs + rect(o, p - 0.65, o + pin_len, p + 0.65) + rect(-o - pin_len, p - 0.65, -o, p + 0.65)
    return cs

def gear(r_root, n, tooth_h, tooth_w, hole=0.0, cu=0, cv=0):
    g = circle(r_root, cu, cv)
    for t in range(n):
        a = 360 * t / n + 180 / n
        g = g + rot_rect(tooth_h + 0.4, tooth_w, a, cu + (r_root + tooth_h / 2 - 0.2) * math.cos(math.radians(a)),
                         cv + (r_root + tooth_h / 2 - 0.2) * math.sin(math.radians(a)))
    if hole:
        g = g - circle(hole, cu, cv)
    return g

def logo_chip_gear():                       # A: solid gear in the chip
    return chip_frame() + gear(3.6, 8, 1.4, 1.5, hole=1.4)

def logo_chip_gear_eye():                   # B: gear whose hub is an eye
    g = gear(4.0, 10, 1.3, 1.3) - lens(5.6, 3.6)
    return chip_frame() + g + (circle(1.0, 0, 0))

def logo_gear_chip():                       # C: big gear, chip in its middle
    g = gear(8.0, 12, 1.9, 2.0) - circle(6.2, 0, 0)
    c = CrossSection.square([6.4, 6.4]).translate([-3.2, -3.2]).offset(0.5, JoinType.Round)
    for i in range(3):
        p = -1.8 + 1.8 * i
        c = c + rect(p - 0.5, 3.6, p + 0.5, 5.0) + rect(p - 0.5, -5.0, p + 0.5, -3.6)
        c = c + rect(3.6, p - 0.5, 5.0, p + 0.5) + rect(-5.0, p - 0.5, -3.6, p + 0.5)
    return g + c - circle(1.0, 0, 0)

def logo_chip_gear_traces():                # D: gear in the chip, pins wired to it with traces
    cs = chip_frame() + gear(2.9, 8, 1.2, 1.3, hole=1.1)
    for a in (45, 135, 225, 315):
        x, y = 4.8 * math.cos(math.radians(a)), 4.8 * math.sin(math.radians(a))
        cs = cs + rot_rect(2.6, 1.0, a, x, y) + circle(0.95, 5.9 * math.cos(math.radians(a)), 5.9 * math.sin(math.radians(a)))
    return cs

def logo_chip_gear_bolt():                  # E: gear in the chip with a bolt cut through the gear
    bolt = [(0.9, 3.1), (-1.9, -0.25), (-0.1, -0.25), (-0.9, -3.1), (1.9, 0.5), (0.1, 0.5)]
    return chip_frame() + (gear(3.6, 8, 1.4, 1.5) - CrossSection([bolt[::-1]], FillRule.NonZero).offset(0.1, JoinType.Round))

def logo_chip_tyre_gear():                  # F: chip whose middle is a tyre with gear-like tread
    tyre = ring(4.3, 2.4, 0, 0) + teeth(12, 4.2, 1.1, 1.1) + circle(1.0, 0, 0)
    for a in (0, 120, 240):
        tyre = tyre + rot_rect(1.0, 2.0, a, 1.5 * math.cos(math.radians(a)), 1.5 * math.sin(math.radians(a)))
    return chip_frame() + tyre

GEAR_LOGOS = [("A. Chip Gear", "the chip with a gear\nwhere the bolt was", logo_chip_gear),
              ("B. Chip Gear Eye", "gear with an eye in the hub:\nsmart + sees + machine", logo_chip_gear_eye),
              ("C. Gear Chip", "flipped: a big gear\nwith the chip inside it", logo_gear_chip),
              ("D. Wired Gear", "gear connected to the chip\nwith 4 circuit traces", logo_chip_gear_traces),
              ("E. Gear Bolt", "gear with a lightning bolt\ncut through it", logo_chip_gear_bolt)]

def logo_bolt_small(d=11.0):                 # E made for small prints: chunky 8-tooth gear, fat bolt, no chip
    bolt = [(0.9, 3.1), (-1.9, -0.25), (-0.1, -0.25), (-0.9, -3.1), (1.9, 0.5), (0.1, 0.5)]
    g = gear(4.0, 8, 1.6, 2.2)
    b = CrossSection([bolt[::-1]], FillRule.NonZero).scale([0.95, 0.95]).offset(0.3, JoinType.Round)   # keeps a solid ring of gear round it
    k = d / 11.2
    return g.scale([k, k]), b.scale([k, k])     # (gear, bolt) so parts can raise the gear and cut the bolt
