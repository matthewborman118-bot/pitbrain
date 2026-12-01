import os, sys, math, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import make_mount as M
from manifold3d import Manifold
from zrender import render
def P(m, c):
    mm = m.to_mesh(); return (np.array(mm.vert_properties)[:, :3], np.array(mm.tri_verts), matplotlib.colors.to_rgb(c))
plate, art = M.build(); fan = M.fan_model(); pi = M.pi_model()
PL, AR = "#2b2f36", "#ff7a1a"
full = [P(plate, PL), P(art, AR), P(fan, "#9aa3ad"), P(pi["board"], "#1f8a4c"), P(pi["usb"], "#c9ced6"),
        P(pi["ports"], "#c9ced6"), P(pi["gpio"], "#222"), P(pi["cpu"], "#bbb"), P(pi["sd"], "#3a6fd8")]
bk = Manifold.extrude(M.back_art(), 0.05).translate([0, 0, -0.06])
bare = [P(plate, PL), P(art, AR)]
backv = [P(plate, PL), P(bk, AR)]
out = os.environ.get("OUT", HERE)
tag = os.environ.get("TAG", "v4")
imgs = [("With Pi 3B+ and %d mm fan" % M.FAN, render(full, el=32, az=-125, W=1000, H=760)),
        ("Front: big words + logos", render(bare, el=89.9, az=-90, W=1000, H=760)),
        ("Back (against the TV): info card", np.rot90(render(backv, el=-89.5, az=-90, W=1000, H=760), 2)),
        ("Side view: fan aimed at the CPU", render(full, el=0.1, az=-90, W=1000, H=760))]
fig, ax = plt.subplots(2, 2, figsize=(16, 12.6), dpi=110)
for a, (t, im) in zip(ax.flat, imgs):
    a.imshow(im); a.set_title(t, fontsize=15, weight="bold"); a.axis("off")
b = (plate + art).bounding_box()
fig.suptitle("networkpi TV-back mount %s   |   %.2f x %.2f in plate, %.2f in tall with arms   |   fan tilt %.0f deg"
             % (tag, (b[3] - b[0]) / 25.4, (b[4] - b[1]) / 25.4, (b[5] - b[2]) / 25.4, math.degrees(M.ALPHA)), fontsize=17, weight="bold")
plt.tight_layout(); plt.savefig(os.path.join(out, "networkpi_mount_%s_preview.png" % tag)); print("ok")
