"""Tiny numpy z-buffer renderer with outlines (no GPU needed)."""
import numpy as np
def look(el, az):
    e, a = np.radians(el), np.radians(az)
    d = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])   # toward camera
    r = np.cross([0, 0, 1], d); r /= np.linalg.norm(r); u = np.cross(d, r)
    return np.stack([r, u, d])
def render(parts, el=30, az=-60, W=900, H=700, ss=2, pad=0.08, light=(0.3, -0.5, 0.8), bg=(1, 1, 1)):
    R = look(el, az); W2, H2 = W * ss, H * ss
    allv = np.vstack([v for v, f, c in parts]) @ R.T
    lo, hi = allv.min(0), allv.max(0); span = max((hi[0] - lo[0]) / W2, (hi[1] - lo[1]) / H2) * (1 + 2 * pad)
    ctr = (lo + hi) / 2
    img = np.ones((H2, W2, 3)) * bg; zb = np.full((H2, W2), -1e9); idb = np.full((H2, W2), -1)
    nb = np.zeros((H2, W2, 3))
    Lw = np.array(light) / np.linalg.norm(light); pid = 0
    for v, f, col in parts:
        p = v @ R.T; sx = (p[:, 0] - ctr[0]) / span + W2 / 2; sy = H2 / 2 - (p[:, 1] - ctr[1]) / span; sz = p[:, 2]
        tri = v[f]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
        shade = 0.35 + 0.5 * np.clip(n @ Lw, 0, 1) + 0.15 * np.clip(n @ R[2], 0, 1)
        col = np.array(col)
        for k, (a, b, c) in enumerate(f):
            if (n[k] @ R[2]) <= 0: continue
            xs = np.array([sx[a], sx[b], sx[c]]); ys = np.array([sy[a], sy[b], sy[c]])
            x0, x1 = int(max(0, np.floor(xs.min()))), int(min(W2 - 1, np.ceil(xs.max())))
            y0, y1 = int(max(0, np.floor(ys.min()))), int(min(H2 - 1, np.ceil(ys.max())))
            if x1 < x0 or y1 < y0: continue
            X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(den) < 1e-9: continue
            w0 = ((ys[1] - ys[2]) * (X - xs[2]) + (xs[2] - xs[1]) * (Y - ys[2])) / den
            w1 = ((ys[2] - ys[0]) * (X - xs[2]) + (xs[0] - xs[2]) * (Y - ys[2])) / den
            w2 = 1 - w0 - w1; m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not m.any(): continue
            z = w0 * sz[a] + w1 * sz[b] + w2 * sz[c]
            sl = (slice(y0, y1 + 1), slice(x0, x1 + 1)); zz = zb[sl]; upd = m & (z > zz)
            zz[upd] = z[upd]; img[sl][upd] = np.clip(col * shade[k], 0, 1); nb[sl][upd] = n[k]; idb[sl][upd] = pid
        pid += 1
    # outlines: normal or depth jumps
    edge = np.zeros((H2, W2), bool)
    for dy, dx in ((0, 1), (1, 0)):
        nd = np.linalg.norm(nb - np.roll(np.roll(nb, dy, 0), dx, 1), axis=2) > 0.5
        zd = np.abs(zb - np.roll(np.roll(zb, dy, 0), dx, 1)) > 2.5 * span * 0 + 1.5
        idd = idb != np.roll(np.roll(idb, dy, 0), dx, 1)
        edge |= nd | zd | idd
    img[edge] = img[edge] * 0.25
    img = img.reshape(H, ss, W, ss, 3).mean((1, 3))
    return img
