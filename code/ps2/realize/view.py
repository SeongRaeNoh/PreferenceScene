from __future__ import annotations

import math

from . import core

LENS, SENSOR, ASPECT = 23.0, 36.0, 768 / 1024
NEAR_D, NEAR_COV = 2.4, 0.015
MID_D, MID_COV, MID_H = 3.4, 0.06, 0.9
MOVABLE = {"plant", "floor_lamp", "sculpture", "pedestal", "plinth", "ottoman", "basket", "play_tent", "rocking_horse",
           "bean_bag", "cushion", "easel", "globe", "coat_rack", "magazine_rack", "trash_can", "toy_box", "toy",
           "speaker", "fan", "rocking_chair", "chest_trunk"}
DROP_OK = {"plant", "floor_lamp", "basket", "trash_can", "fan", "speaker", "coat_rack", "magazine_rack"}
MOVABLE_IDS = ("accent_chair", "pouf", "floor_cushion")


class EyeCam:
    def __init__(self, sh):
        wall, off, wd = sh["door"]
        (px, py), (ux, uy), (nx, ny), _ = core.wall_frame(sh, wall)
        s = off + wd / 2
        self.o = (px + ux * s - nx * 0.2, py + uy * s - ny * 0.2, 1.45)
        t = (sh["W"] / 2, sh["D"] / 2, 0.75)
        f = [t[i] - self.o[i] for i in range(3)]
        n = math.sqrt(sum(v * v for v in f))
        self.f = [v / n for v in f]
        r = (self.f[1], -self.f[0], 0.0)
        n = math.hypot(r[0], r[1])
        self.r = (r[0] / n, r[1] / n, 0.0)
        fx, fy, fz = self.f
        rx, ry, rz = self.r
        self.u = (ry * fz - rz * fy, rz * fx - rx * fz, rx * fy - ry * fx)
        self.tx = SENSOR / 2 / LENS
        self.ty = self.tx * ASPECT

    def proj(self, p):
        d = [p[i] - self.o[i] for i in range(3)]
        z = sum(d[i] * self.f[i] for i in range(3))
        if z < 0.1:
            return None
        return (sum(d[i] * self.r[i] for i in range(3)) / z / self.tx,
                sum(d[i] * self.u[i] for i in range(3)) / z / self.ty, z)

    def cover(self, o, n=4):
        c, s_ = math.cos(o["yaw"]), math.sin(o["yaw"])
        hw, hd, h = o["size"][0] / 2, o["size"][1] / 2, o["size"][2]
        z0 = o.get("z", 0.0)
        xs, ys, zmin = [], [], 1e9
        for i in range(n):
            for j in range(n):
                for k in range(n):
                    dx, dy = -hw + 2 * hw * i / (n - 1), -hd + 2 * hd * j / (n - 1)
                    q = self.proj((o["x"] + c * dx - s_ * dy, o["y"] + s_ * dx + c * dy, z0 + h * k / (n - 1)))
                    if q is None:
                        continue
                    xs.append(q[0])
                    ys.append(q[1])
                    zmin = min(zmin, q[2])
        if not xs:
            return 0.0, 1e9
        x0, x1 = max(-1.0, min(xs)), min(1.0, max(xs))
        y0, y1 = max(-1.0, min(ys)), min(1.0, max(ys))
        if x1 <= x0 or y1 <= y0:
            return 0.0, zmin
        return (x1 - x0) * (y1 - y0) / 4.0, zmin

    def occludes(self, o):
        cov, dep = self.cover(o)
        top = o.get("z", 0.0) + o["size"][2]
        return (dep < NEAR_D and cov > NEAR_COV) or (dep < MID_D and cov > MID_COV and top > MID_H), cov, dep


def clear_eye(R, spots):
    cam = EyeCam(R.sh)
    log = []
    for o in list(R.objs):
        if o.get("layer") in ("floor", "skin", "ceiling") or o.get("on") or o.get("placement") == "wall_mounted":
            continue
        occ, cov, dep = cam.occludes(o)
        if not occ:
            continue
        if o.get("type") not in MOVABLE and not o["id"].startswith(MOVABLE_IDS):
            log.append(f"kept:{o['id']}:{cov:.3f}@{dep:.1f}m")
            continue
        kids = [k for k in R.objs if k.get("on") == o["id"]]
        R.objs = [k for k in R.objs if k is not o and k not in kids]
        moved = None
        for (x, y) in spots:
            o2 = dict(o, x=round(x, 4), y=round(y, 4))
            if R.conflict(o2) or cam.occludes(o2)[0]:
                continue
            dx, dy = o2["x"] - o["x"], o2["y"] - o["y"]
            k2 = [dict(k, x=round(k["x"] + dx, 4), y=round(k["y"] + dy, 4)) for k in kids]
            R.objs.append(o2)
            if any(R.conflict(k) for k in k2):
                R.objs.pop()
                continue
            R.objs.extend(k2)
            for t in R.tops:
                if t.get("id") == o["id"]:
                    t["x"], t["y"] = t["x"] + dx, t["y"] + dy
            moved = o2
            break
        if moved is not None:
            log.append(f"moved:{o['id']}:{cov:.3f}@{dep:.1f}m->({moved['x']:.2f},{moved['y']:.2f})")
        elif o.get("type") not in DROP_OK and not o["id"].startswith("accent_chair"):
            R.objs.extend([o] + kids)
            log.append(f"kept_nospot:{o['id']}:{cov:.3f}@{dep:.1f}m")
        else:
            R.dropped.append(f"{o['id']}:eye_clear")
            R.dropped.extend(f"{k['id']}:eye_clear_child" for k in kids)
            log.append(f"dropped:{o['id']}:{cov:.3f}@{dep:.1f}m")
    return log
