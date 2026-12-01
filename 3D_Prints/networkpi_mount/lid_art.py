"""Lid top art in a 'view' frame: u = right, v = up, as seen standing behind the car (up = car front).
Origin = lid centre. Everything returned is one CrossSection to engrave."""
import math
from manifold3d import CrossSection, FillRule, JoinType, OpType
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties

def text(s, size, cx, cy, bold=True, italic=False, width=None):
    fp = FontProperties(family="DejaVu Sans", weight="bold" if bold else "normal",
                        style="oblique" if italic else "normal")
    tp = TextPath((0, 0), s, size=size, prop=fp)
    polys = [p for p in tp.to_polygons() if len(p) >= 3]
    cs = CrossSection([[(float(x), float(y)) for x, y in p] for p in polys], FillRule.EvenOdd)
    b = cs.bounds()
    cs = cs.translate([-(b[0] + b[2]) / 2, -(b[1] + b[3]) / 2])
    if width:
        k = width / (b[2] - b[0]); cs = cs.scale([k, k])
    return cs.translate([cx, cy])

def rect(u0, v0, u1, v1):
    return CrossSection.square([u1 - u0, v1 - v0]).translate([u0, v0])

def circle(r, cu, cv):
    return CrossSection.circle(r, 64).translate([cu, cv])

def ring(r_out, r_in, cu, cv):
    return circle(r_out, cu, cv) - circle(r_in, cu, cv)

def checker(u0, v0, cols, rows, sq):
    cs = CrossSection()
    for i in range(cols):
        for j in range(rows):
            if (i + j) % 2 == 0:
                cs = cs + rect(u0 + i * sq - 0.06, v0 + j * sq - 0.06, u0 + (i + 1) * sq + 0.06, v0 + (j + 1) * sq + 0.06)
    return cs

def poly(pts):
    return CrossSection([pts], FillRule.Positive)

def truck(cu, cv, w):
    """monster truck facing right, w = overall width (mm)."""
    k = w / 40.0
    def P(pts): return [(cu + x * k, cv + y * k) for x, y in pts]
    body = poly(P([(-18, 2), (17, 2), (19, 6), (17, 8), (-16, 8), (-19, 6)]))
    cab = poly(P([(-9, 8), (8, 8), (4, 14.5), (-6, 14.5)]))
    win = poly(P([(-5.5, 9.3), (5, 9.3), (2.5, 13.2), (-4.5, 13.2)]))
    stripe = rect(cu - 15 * k, cv + 4.6 * k, cu + 14 * k, cv + 5.6 * k)
    cs = body + cab - win - stripe
    for wx in (-10.5, 10.5):
        tyre = circle(7.0 * k, cu + wx * k, cv - 3 * k)
        for t in range(14):
            a = 2 * math.pi * t / 14
            tooth = rect(-1.0 * k, 0, 1.0 * k, 1.3 * k).rotate(math.degrees(a) - 90).translate(
                [cu + wx * k + 6.6 * k * math.cos(a), cv - 3 * k + 6.6 * k * math.sin(a)])
            tyre = tyre + tooth
        tyre = tyre - ring(4.6 * k, 3.4 * k, cu + wx * k, cv - 3 * k) - circle(1.4 * k, cu + wx * k, cv - 3 * k)
        cs = cs + tyre
    for i, l in enumerate((7, 5, 3.5)):          # speed lines behind it
        cs = cs + rect(cu - (21 + l) * k, cv + (7 - 2.4 * i) * k, cu - 21 * k, cv + (8 - 2.4 * i) * k)
    return cs

def flag(cu, cv, h):
    k = h / 20.0
    cs = rect(cu - 0.6 * k, cv - 10 * k, cu + 0.6 * k, cv + 10 * k) + circle(1.2 * k, cu, cv + 10 * k)
    sq = 2.6 * k
    cs = cs + checker(cu + 0.6 * k, cv + 9 * k - 3 * sq, 4, 3, sq)
    cs = cs + (rect(cu + 0.6 * k, cv + 9 * k - 3 * sq, cu + 0.6 * k + 4 * sq, cv + 9 * k) -
               rect(cu + 1.4 * k, cv + 9 * k - 3 * sq + 0.8 * k, cu + 0.6 * k + 4 * sq - 0.8 * k, cv + 9 * k - 0.8 * k))
    return cs

def oval_track(cu, cv, w, h):
    r = h / 2
    def stadium(ww, hh):
        rr = hh / 2
        return (rect(cu - ww / 2 + rr, cv - rr, cu + ww / 2 - rr, cv + rr) +
                circle(rr, cu - ww / 2 + rr, cv) + circle(rr, cu + ww / 2 - rr, cv))
    cs = stadium(w, h) - stadium(w - 2.0, h - 2.0)
    cs = cs + (stadium(w - 5.0, h - 5.0) - stadium(w - 7.0, h - 7.0))
    cs = cs + rect(cu - 1.0, cv + h / 2 - 3.5, cu + 1.0, cv + h / 2 - 1.0)     # start line
    return cs

def roundel(cu, cv, r):
    return ring(r, r - 1.1, cu, cv) + text("RC", r * 0.95, cu, cv, width=r * 1.15)

def art(LW, LD, grooves, pcb=None, owner=None):
    """LW x LD lid top; grooves = list of (v0, v1) bands already cut (keep art out of them)."""
    g_front, g_back = sorted(grooves, key=lambda g: -g[0])     # front groove has the larger v
    cs = CrossSection()
    # border line, broken where the grooves cross
    b = 2.6
    outer = rect(-LW / 2 + b, -LD / 2 + b, LW / 2 - b, LD / 2 - b).offset(0, JoinType.Round)
    inner = rect(-LW / 2 + b + 0.9, -LD / 2 + b + 0.9, LW / 2 - b - 0.9, LD / 2 - b - 0.9)
    border = outer - inner
    # dashed like the board edge: 4 mm dash, 1.6 mm gap
    gaps = CrossSection()
    u = -LW / 2 + b + 6.0
    while u < LW / 2 - b - 6.0:
        gaps = gaps + rect(u, -LD, u + 1.6, LD); u += 5.6
    v = -LD / 2 + b + 6.0
    while v < LD / 2 - b - 6.0:
        gaps = gaps + (rect(-LW, v, -LW / 2 + b + 1.5, v + 1.6) + rect(LW / 2 - b - 1.5, v, LW, v + 1.6)); v += 5.6
    border = border - (gaps ^ (rect(-LW, -LD, LW, LD) - rect(-LW / 2 + b + 1.5, -LD / 2 + b + 1.5, LW / 2 - b - 1.5, LD / 2 - b - 1.5)))
    for g0, g1 in grooves:
        border = border - rect(-LW, g0 - 1.2, LW, g1 + 1.2)
    # v12: border, checkers, arrows and oval removed (hard to print on the bed side)
    # ---- middle panel (between the grooves) ----
    top, bot = g_front[0] - 1.6, g_back[1] + 1.6
    mid = (top + bot) / 2
    from logos import logo_chip_gear_bolt          # the SMART RC logo (chip + gear + bolt)
    # v11: every word big and bold, strokes thickened so 0.6 mm cuts stay crisp
    T = lambda *a, **k: text(*a, **k).offset(0.15, JoinType.Round)
    if owner:      # owner's lid: name on top, logo + SMART RC, subtitle (designer credit moves inside)
        cs = cs + T(owner, 8, 0.0, top - 4.6, width=72)
        cs = cs + small_logo(13.0).translate([-LW / 2 + 12.0, top - 18.8])
        cs = cs + T("SMART RC", 12, 11.0, top - 18.8, italic=True, width=52)
        cs = cs + T("SELF-DRIVING RC CAR", 6, 0.0, bot + 5.0, width=80)
    else:
        cs = cs + small_logo(13.0).translate([-LW / 2 + 12.0, top - 7.6])
        cs = cs + T("SMART RC", 12, 11.0, top - 7.6, italic=True, width=52)
        cs = cs + T("SELF-DRIVING RC CAR", 6, 0.0, top - 18.6, width=80)
        cs = cs + T("DESIGNED BY", 6, -13.0, bot + 13.4, width=36)
        cs = cs + T("MATT BORMAN", 8, -13.0, bot + 5.4, width=52)
        cs = cs + truck(LW / 2 - 14.5, bot + 7.6, 21)
    # real board traces fill the empty space of the middle panel, kept 1.3 mm clear of the art
    tr = CrossSection()
    if pcb:
        panel = rect(-LW / 2 + b + 1.8, bot, LW / 2 - b - 1.8, top)
        tr = (trace_art(pcb, 0.0, mid, 1.0) ^ panel) - cs.offset(1.1, JoinType.Round)
        tr = CrossSection.batch_boolean([p for p in tr.decompose() if p.area() > 1.2], OpType.Add) \
            if not tr.is_empty() else tr
    return (cs, tr) if pcb else cs

# ---- real copper traces from the main board, used as background in the empty space ----
import re
from collections import Counter
def board_traces(path):
    t = open(path).read()
    segs = [tuple(map(float, m)) for m in re.findall(
        r"\(segment \(start ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\)", t)]
    vias = [tuple(map(float, m)) for m in re.findall(r"\(via \(at ([-\d.]+) ([-\d.]+)\)", t)]
    return segs, vias

def trace_art(path, cu, cv, scale, width=0.9, flip_v=True):
    segs, vias = board_traces(path)
    xs = [p for s in segs for p in (s[0], s[2])]; ys = [p for s in segs for p in (s[1], s[3])]
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    def M(x, y): return (cu + (x - mx) * scale, cv + (my - y if flip_v else y - my) * scale)
    cs = CrossSection()
    ends = Counter()
    for x0, y0, x1, y1 in segs:
        a, b = M(x0, y0), M(x1, y1)
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1e-6: continue
        if math.hypot(x1 - x0, y1 - y0) < 0.0: continue
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        cs = cs + CrossSection.square([L, width]).translate([0, -width / 2]).rotate(ang).translate(list(a))
        cs = cs + circle(width / 2, *a) + circle(width / 2, *b)
        ends[(round(x0, 2), round(y0, 2))] += 1; ends[(round(x1, 2), round(y1, 2))] += 1
    for (x, y), n in ends.items():          # a trace that stops = a pad: draw a solder-pad ring
        if n == 1:
            cs = cs + ring(1.35, 0.55, *M(x, y))
    for x, y in vias:
        cs = cs + ring(1.1, 0.45, *M(x, y))
    return cs

# ---- inside of the lid: car Wi-Fi card. View = lid flipped over left-to-right, car front at top ----
def wifi_icon(cu, cv, s):
    cs = circle(0.9 * s, cu, cv)
    for r in (2.4, 3.9, 5.4):
        band = ring(r * s + 0.5, r * s - 0.5, cu, cv)
        wedge = CrossSection([[(cu, cv), (cu + 9 * s, cv + 9 * s), (cu - 9 * s, cv + 9 * s)]], FillRule.NonZero)
        cs = cs + (band ^ wedge)
    return cs

def small_logo(d):
    from logos import logo_bolt_small
    g, b = logo_bolt_small(d)
    return g - b                    # gear is cut, bolt stays solid

def inside_art(IW, ID, ssid, pw, page, dash=None, designer=False):
    from logos import logo_chip_gear_bolt
    T = lambda *a, **k: text(*a, **k).offset(0.15, JoinType.Round)
    cs = CrossSection()
    frame = rect(-IW / 2, -ID / 2, IW / 2, ID / 2) - rect(-IW / 2 + 1.2, -ID / 2 + 1.2, IW / 2 - 1.2, ID / 2 - 1.2)
    top = ID / 2 - 2.5
    cs = cs + wifi_icon(-IW / 2 + 11.0, top - 8.5, 1.1)
    cs = cs + T("CAR WI-FI", 9, 7.0, top - 5.8, width=50)
    rows = [("NAME", ssid), ("PASS", pw), ("PAGE", page)]
    v = top - 16.0
    for label, val in rows:
        cs = cs + T(label, 6, -IW / 2 + 11.5, v, width=16)
        cs = cs + T(val, 8, 11.0, v, width=min(54, 5.0 * len(val)))
        v -= 8.8
    cs = cs + T("NEVER USB + BATTERY", 6, 0, v - 1.4, width=IW - 8.0)
    cs = cs + small_logo(11.0).translate([-IW / 2 + 8.5, -ID / 2 + 7.4])
    if designer:
        cs = cs + T("DESIGNED BY", 6, 6.0, -ID / 2 + 10.6, width=36)
        cs = cs + T("MATT BORMAN", 6, 6.0, -ID / 2 + 4.2, width=50)
    else:
        cs = cs + T("SMART RC", 8, 6.0, -ID / 2 + 7.0, italic=True, width=46)
    return cs
