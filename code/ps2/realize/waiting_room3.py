from __future__ import annotations

import hashlib
import itertools
import math

from . import build as B, core, kit3, param_layout as PL, spec3, view
from .living3 import BUILDERS3, _painting, _slats
from .rooms import PI, floor_plants, hints

ROOM = "waiting_room"
LACQUER = {"rgb": [0.016, 0.016, 0.018], "rough": 0.06}


def kmats(P, M) -> dict:
    X = kit3.mats(P, M)
    if P.kit["kit"] == "artdeco":
        X["wood"] = dict(LACQUER)
        X["metal"] = M.metal("brass")
    return X


def shift(p, dx=0.0, dy=0.0, dz=0.0):
    for q in p.parts:
        q["c"] = [round(q["c"][0] + dx, 4), round(q["c"][1] + dy, 4), round(q["c"][2] + dz, 4)]
    return p


def rot90(p, n=1):
    for _ in range(n % 4):
        for q in p.parts:
            x, y, z = q["c"]
            q["c"] = [round(-y, 4), round(x, 4), z]
            if q["p"] in ("box", "rbox"):
                q["s"] = [q["s"][1], q["s"][0], q["s"][2]]
            elif q["p"] == "cyl" and q["ax"] in ("x", "y"):
                q["ax"] = "y" if q["ax"] == "x" else "x"
            elif q["p"] == "sph":
                q["sc"] = [q["sc"][1], q["sc"][0], q["sc"][2]]
    return p


def merge(dst, src):
    dst.parts.extend(src.parts)
    dst.mats.update(src.mats)
    return dst


def fixed_asset(t, uid=None, w=None, d=None, h=None, k=0, used=()):
    pool = [a for a in core.pool(t) if not a.get("junk")]
    if uid:
        for a in pool:
            if a["uid"].startswith(uid):
                return a
    cands = []
    for a in pool:
        if a["uid"] in used:
            continue
        if (w and not (w[0] <= a["size_w_m"] <= w[1])) or (d and not (d[0] <= a["size_d_m"] <= d[1])) or \
                (h and not (h[0] <= a["size_h_m"] <= h[1])):
            continue
        cands.append((hashlib.md5(f"t5f:{t}:{a['uid']}".encode()).hexdigest(), a))
    cands.sort(key=lambda c: c[0])
    return cands[min(k, len(cands) - 1)][1] if cands else None


def _fr(k):
    return {"industrial": "k", "contemporary": "s", "rattan": "c"}.get(k, "w")


def _mats_into(p, P, M):
    X = kmats(P, M)
    u = P.kind["uphol"][2]
    fab = M.fabric(u["col"], u["kind"], 0.5)
    if u.get("rough") is not None:
        fab["rough"] = u["rough"]
    p.mat("u", **fab)
    p.mat("w", **X["wood"])
    p.mat("m", **X["metal"])
    p.mat("k", **X["black"])
    p.mat("s", **X["white"])
    p.mat("c", **X["cane"])
    p.mat("g", **X["glass"])
    return X


def _base(p, k, w, d, top, ft=0.05, legs="corners"):
    if k == "rattan":
        p.box([0, 0, top / 2], [w - 0.006, d - 0.006, top], "c")
        for sx in (-w / 2 + 0.018, w / 2 - 0.018):
            for sy in (-d / 2 + 0.018, d / 2 - 0.018):
                p.cyl([sx, sy, top / 2], 0.021, top, "w", n=12)
        return
    if k == "traditional":
        p.box([0, 0, top - 0.06], [w - 0.006, d - 0.006, 0.12], "w")
        p.rbox([0, 0, top - 0.007], [w, d, 0.016], "w", r=0.006)
        kit3._legs(p, "traditional", w - 0.03, d - 0.03, top - 0.115, 0.05, "w", r=0.02)
        return
    if k == "artdeco":
        p.rbox([0, 0, top - ft / 2], [w - 0.006, d - 0.006, ft], "w", r=0.02)
        p.box([0, -d / 2 + 0.001, top - ft / 2], [w - 0.04, 0.006, 0.016], "m")
        for sx in (-w / 2 + 0.06, w / 2 - 0.06):
            for sy in (-d / 2 + 0.06, d / 2 - 0.06):
                p.cyl([sx, sy, (top - ft) / 2 + 0.02], 0.016, top - ft - 0.035, "w", r2=0.028, n=16, sm=True)
                p.cyl([sx, sy, 0.02], 0.02, 0.04, "m", n=16)
        return
    fr = _fr(k)
    lg = {"industrial": "k", "contemporary": "m"}.get(k, "w")
    if k == "contemporary":

        p.rbox([0, 0, top - 0.035], [w - 0.006, d - 0.006, 0.07], "s", r=0.02)
        lh = top - 0.066
        for sx in (-w / 2 + 0.04, w / 2 - 0.04):
            for sy in (-d / 2 + 0.05, d / 2 - 0.05):
                p.cyl([sx, sy, 0.02 + lh / 2], 0.017, lh, "m", n=14)
            p.cyl([sx, 0, 0.015], 0.015, d - 0.08, "m", ax="y", n=12)
        return
    else:
        p.rbox([0, 0, top - ft / 2], [w - 0.006, d - 0.006, ft], fr, r=0.012)
    kit3._legs(p, k, w - 0.03, d - 0.03, top - ft + 0.004, 0.05 if k != "midcentury" else 0.08, lg, r=0.02)
    if k == "industrial":
        for sy in (-d / 2 + 0.065, d / 2 - 0.065):
            p.box([0, sy, 0.14], [w - 0.12, 0.022, 0.022], "k")


def chair3(P, M, w=0.6, d=0.62, seat_h=0.45, back_h=0.86, arms=("L", "R"), n=1, back=True):
    k = P.kit["kit"]
    p = core.Parts()
    _mats_into(p, P, M)
    ct = 0.1
    fz = seat_h - ct
    aw = 0.065
    il = -w / 2 + (aw + 0.004 if "L" in arms else 0.01)
    ir = w / 2 - (aw + 0.004 if "R" in arms else 0.01)
    arm_top = seat_h + 0.21
    _base(p, k, w, d - 0.07 if back else d, fz, legs="corners")
    if back:
        for q in p.parts:
            q["c"][1] = round(q["c"][1] - 0.035, 4)
    seg = (ir - il) / n
    for i in range(n):
        p.rbox([il + seg * (i + 0.5), -0.035 if back else 0.0, fz + ct / 2 + 0.003], [seg - 0.012, d - 0.13, ct], "u",
               r=0.035)
    if back:
        bh = back_h - seat_h
        by = d / 2 - 0.07 - 0.06
        for i in range(n):
            p.rbox([il + seg * (i + 0.5), by, seat_h + 0.006 + (bh - 0.02) / 2], [seg - 0.014, 0.12, bh - 0.02], "u", r=0.04)
        yb = d / 2 - 0.035
        hb = back_h + 0.03
        if k == "scandi":
            for sx in (-w / 2 + 0.03, w / 2 - 0.03):
                p.cyl([sx, yb, hb / 2], 0.02, hb, "w", r2=0.016, n=14, sm=True)
            p.rbox([0, yb, hb - 0.03], [w - 0.02, 0.05, 0.06], "w", r=0.02)
            p.box([0, yb + 0.004, fz + 0.04], [w - 0.07, 0.03, 0.05], "w")
        elif k == "midcentury":
            p.rbox([0, yb, (fz - 0.03 + hb) / 2], [w - 0.01, 0.045, hb - fz + 0.03], "w", r=0.018)
            for sx in (-w / 2 + 0.05, w / 2 - 0.05):
                p.cyl([sx, yb, (fz - 0.03) / 2], 0.012, fz - 0.03, "w", r2=0.024, n=16, sm=True)
        elif k == "traditional":
            for sx in (-w / 2 + 0.028, w / 2 - 0.028):
                p.box([sx, yb, (hb + 0.06) / 2], [0.05, 0.06, hb + 0.06], "w")
            p.rbox([0, yb, hb + 0.03], [w + 0.02, 0.066, 0.09], "w", r=0.02)
            p.sph([0, yb, hb + 0.08], 0.07, "w", sc=(2.4, 0.45, 0.8), sm=True)
            p.box([0, yb + 0.004, fz + 0.03], [w - 0.07, 0.05, 0.06], "w")
        elif k == "industrial":
            for sx in (-w / 2 + 0.018, w / 2 - 0.018):
                p.box([sx, yb, hb / 2], [0.032, 0.032, hb], "k")
            p.box([0, yb, hb - 0.016], [w - 0.04, 0.03, 0.03], "k")
            p.box([0, yb + 0.004, fz + 0.03], [w - 0.04, 0.026, 0.03], "k")
        elif k == "contemporary":
            p.rbox([0, yb, (fz - 0.07 + hb) / 2], [w - 0.004, 0.05, hb - fz + 0.07], "s", r=0.02)
            for sx in (-w / 2 + 0.05, w / 2 - 0.05):
                p.cyl([sx, yb, (fz - 0.07) / 2], 0.012, fz - 0.07, "m", n=12)
        elif k == "rattan":
            p.box([0, yb, hb / 2], [w - 0.004, 0.05, hb], "c")
            p.rbox([0, yb, hb + 0.012], [w + 0.01, 0.07, 0.03], "w", r=0.01)
        else:
            p.rbox([0, yb, (fz - 0.05 + hb) / 2], [w - 0.004, 0.055, hb - fz + 0.05], "w", r=0.025)
            p.cyl([0, yb, hb], w / 2 - 0.004, 0.055, "w", ax="y", n=36)
            p.cyl([0, yb - 0.029, hb], w / 2 - 0.03, 0.004, "m", ax="y", n=36)
            p.box([0, yb - 0.03, hb - 0.12], [w - 0.03, 0.006, 0.02], "m")
    ya, la = (-0.035 if back else 0.0), (d - 0.07 if back else d)
    for side in arms:
        sx = -1 if side == "L" else 1
        ax = sx * (w / 2 - aw / 2)
        if k == "scandi":
            p.cyl([ax, ya - la / 2 + 0.07, (fz + arm_top) / 2], 0.018, arm_top - fz, "w", r2=0.015, n=12, sm=True)
            p.rbox([ax, ya, arm_top], [aw, la - 0.02, 0.035], "w", r=0.015)
        elif k == "midcentury":
            p.box([ax, ya - la / 2 + 0.06, (fz + arm_top) / 2], [0.04, 0.04, arm_top - fz], "w")
            p.rbox([ax, ya + 0.01, arm_top], [0.085, la + 0.01, 0.032], "w", r=0.014)
        elif k == "traditional":
            p.box([ax, ya, (fz + arm_top) / 2], [aw, la - 0.1, arm_top - fz], "w")
            p.cyl([ax, ya, arm_top], 0.045, la - 0.05, "w", ax="y", n=20, sm=True)
        elif k == "industrial":
            p.box([ax, ya - la / 2 + 0.04, (fz + arm_top) / 2], [0.03, 0.03, arm_top - fz], "k")
            p.box([ax, ya, arm_top - 0.015], [0.03, la - 0.04, 0.03], "k")
            p.rbox([ax, ya, arm_top + 0.017], [0.08, la - 0.1, 0.034], "w", r=0.008)
        elif k == "contemporary":
            p.rbox([ax, ya, (fz - 0.07 + arm_top) / 2], [aw, la - 0.03, arm_top - fz + 0.07], "s", r=0.02)
            p.cyl([ax, ya, arm_top + 0.012], 0.012, la - 0.06, "m", ax="y", n=12)
        elif k == "rattan":
            p.box([ax, ya, arm_top / 2], [aw, la - 0.03, arm_top], "c")
            p.rbox([ax, ya, arm_top + 0.012], [aw + 0.015, la, 0.026], "w", r=0.01)
        else:
            p.rbox([ax, ya, (fz - 0.05 + arm_top) / 2], [aw, la - 0.03, arm_top - fz + 0.05], "w", r=0.03)
            p.box([ax, ya, arm_top + 0.003], [aw - 0.02, la - 0.08, 0.008], "m")
    return p


def bench3(P, M, L=2.1, d=0.46, h=0.46):
    k = P.kit["kit"]
    p = core.Parts()
    X = _mats_into(p, P, M)
    if k == "scandi" and SCANDI_BENCH_MUL:
        p.mat("w", **dict(X["wood"], mul=B.rgb(SCANDI_BENCH_MUL)))
    ct = 0.12
    if k == "rattan":

        top = h - ct
        p.box([0, 0, top - 0.06], [L - 0.006, d - 0.006, 0.12], "c")
        for sx in (-L / 2 + 0.03, 0.0, L / 2 - 0.03):
            for sy in (-d / 2 + 0.03, d / 2 - 0.03):
                p.cyl([sx, sy, (top - 0.118) / 2], 0.022, top - 0.118, "w", n=12, sm=True)
        p.box([0, 0, 0.09], [L - 0.1, d - 0.1, 0.02], "c")
    else:
        _base(p, k, L, d, h - ct)
    p.rbox([0, 0, h - ct / 2 + 0.003], [L - 0.02, d - 0.02, ct], "u", r=0.035)

    if k in ("scandi", "midcentury", "industrial", "contemporary", "artdeco"):
        lg = {"industrial": "k", "contemporary": "m"}.get(k, "w")
        for sy in (-d / 2 + 0.065, d / 2 - 0.065):
            if k == "industrial":
                p.box([0, sy, (h - ct - 0.05) / 2], [0.035, 0.035, h - ct - 0.05], lg)
            else:
                p.cyl([0, sy, (h - ct - 0.05) / 2], 0.016, h - ct - 0.05, lg, r2=0.022, n=14, sm=True)
    return p


def stool3(P, M, w=0.55, d=0.45, h=0.42):
    p = core.Parts()
    _mats_into(p, P, M)
    _base(p, P.kit["kit"], w, d, h - 0.12)
    p.rbox([0, 0, h - 0.06 + 0.003], [w - 0.02, d - 0.02, 0.12], "u", r=0.04)
    return p


def round_table3(P, M, r=0.5, h=0.42):
    k = P.kit["kit"]
    if k == "rattan":
        return kit3.coffee_table(P, M, 2 * r, 2 * r, h)
    p = core.Parts()
    X = _mats_into(p, P, M)
    if k == "contemporary":
        p.cyl([0, 0, h - 0.011], r, 0.022, "g", n=40)
        p.cyl([0, 0, 0.14], r * 0.78, 0.03, "s", n=40, sm=True)
        for a in range(4):
            x, y = 0.62 * r * math.cos(a * PI / 2 + PI / 4), 0.62 * r * math.sin(a * PI / 2 + PI / 4)
            p.cyl([x, y, (h - 0.022) / 2], 0.018, h - 0.024, "m", n=14)
        return p
    tt = {"industrial": 0.055, "traditional": 0.045}.get(k, 0.035)
    p.cyl([0, 0, h - tt / 2], r, tt, "w", n=44, sm=True)
    if k == "traditional":
        p.cyl([0, 0, h - tt - 0.008], r + 0.012, 0.016, "w", n=44, sm=True)
        p.cyl([0, 0, (h - tt) / 2], 0.06, h - tt - 0.1, "w", r2=0.09, n=20, sm=True)
        p.sph([0, 0, (h - tt) * 0.45], 0.1, "w", sm=True)
        for a in range(4):
            p.rbox([0.16 * math.cos(a * PI / 2), 0.16 * math.sin(a * PI / 2), 0.03], [0.34, 0.07, 0.06], "w", r=0.02,
                   rz=a * PI / 2)
        return p
    if k == "artdeco":
        p.cyl([0, 0, h - tt - 0.004], r + 0.008, 0.008, "m", n=44)
        p.cyl([0, 0, (h - tt) / 2], r * 0.42, h - tt - 0.03, "w", r2=r * 0.3, n=32, sm=True)
        p.cyl([0, 0, 0.015], r * 0.5, 0.03, "m", n=32)
        return p
    q = r * 0.62
    kit3._legs(p, k, 2 * q, 2 * q, h - tt + 0.004, 0.0, "k" if k == "industrial" else "w", r=0.022)
    if k == "industrial":
        p.box([0, 0, 0.12], [2 * q, 0.03, 0.03], "k")
        p.box([0, 0, 0.15], [0.03, 2 * q, 0.03], "k")
    if k == "midcentury":
        p.cyl([0, 0, 0.16], r * 0.7, 0.02, "w", n=36, sm=True)
    return p


def reception3(P, M, w=1.8, d=0.78, h=1.08):
    k = P.kit["kit"]
    df = 0.34
    if k == "artdeco":
        f = core.Parts()
        _mats_into(f, P, M)
        f.rbox([0, 0, h / 2], [w, df, h], "w", r=0.06)
        for z in (0.12, h - 0.1):
            f.box([0, -df / 2 + 0.001, z], [w - 0.1, 0.006, 0.02], "m")
    else:
        f = kit3.sideboard(P, M, w, df, h)
        if k == "industrial":
            f.box([0, -df / 2 + 0.035, h / 2 + 0.02], [w - 0.09, 0.02, h - 0.16], "w")
    shift(f, 0, -d / 2 + df / 2, 0)
    p = core.Parts()
    X = _mats_into(p, P, M)
    merge(p, f)
    top = "s" if k == "contemporary" else "w"
    p.box([0, -d / 2 + df + (d - df) / 2 + 0.003, 0.74], [w - 0.04, d - df - 0.006, 0.035], top)
    for sx in (-w / 2 + 0.03, w / 2 - 0.03):
        p.box([sx, -d / 2 + df + (d - df) / 2 + 0.003, 0.37], [0.04, d - df - 0.03, 0.74], top)
    p.rbox([0, -d / 2 + 0.17, h + 0.03], [w + 0.03, 0.3, 0.035], "s" if k in ("contemporary", "scandi") else "w",
           r=0.01)
    p.mat("scr", **{"rgb": [0.02, 0.02, 0.025], "rough": 0.25})
    mx = -w * 0.18
    p.box([mx, d / 2 - 0.2, 0.757 + 0.15], [0.04, 0.04, 0.3], "scr")
    p.box([mx, d / 2 - 0.22, 0.757 + 0.32], [0.56, 0.025, 0.34], "scr")
    return p


ART = spec3.FIXED["art"]


def info_screen(M, w=0.74, h=1.26):
    p = core.Parts()
    p.mat("k", **{"rgb": [0.02, 0.02, 0.02], "rough": 0.25})
    p.mat("b", **{"rgb": [0.06, 0.16, 0.36], "emit": 1.6, "emit_rgb": [0.25, 0.45, 1.0], "rough": 0.3})
    p.mat("t", **{"rgb": [0.9, 0.92, 0.95], "emit": 3.0, "emit_rgb": [0.95, 0.97, 1.0], "rough": 0.3})
    p.mat("a", **{"rgb": [0.95, 0.65, 0.15], "emit": 3.0, "emit_rgb": [1.0, 0.7, 0.2], "rough": 0.3})
    p.mat("e", **{"rgb": [0.2, 0.8, 0.35], "emit": 3.0, "emit_rgb": [0.3, 1.0, 0.45], "rough": 0.3})
    p.box([0, 0, h / 2], [w, 0.045, h], "k")
    p.box([0, -0.024, h / 2], [w - 0.05, 0.004, h - 0.05], "b")
    p.box([0, -0.0275, h - 0.11], [w - 0.09, 0.004, 0.1], "t")
    for i in range(9):
        z = h - 0.25 - i * 0.105
        L = (0.62, 0.48, 0.55, 0.4, 0.6, 0.5, 0.36, 0.58, 0.44)[i]
        p.box([-w / 2 + 0.07 + L * (w - 0.2) / 2, -0.0275, z], [L * (w - 0.2), 0.004, 0.035], "t")
        p.box([w / 2 - 0.08, -0.0275, z], [0.07, 0.004, 0.045], "a" if i % 3 == 1 else "e")
    return p


def pottery_shelf(M, w=0.78, h=1.8, d=0.34, seed=0):
    r = B.rnd("t5f_pottery", seed)
    p = core.Parts()
    p.mat("o", **{"acg": "acg:Wood048", "tile": [1.0, 1.0], "rough": 0.5})
    p.mat("k", **M.metal("black"))
    glaze = ["#b5482f", "#7f9a86", "#efe7d6", "#3c3a38", "#c98f4e", "#5a7a8c"]
    for i, c in enumerate(glaze):
        p.mat(f"p{i}", **{"rgb": B.rgb(c), "rough": 0.3})
    books = ["#1f3b5a", "#8c3b2e", "#d9a441", "#2e5e4e", "#e6d5b8"]
    for i, c in enumerate(books):
        p.mat(f"b{i}", **{"rgb": B.rgb(c), "rough": 0.7})
    for sx in (-w / 2 + 0.012, w / 2 - 0.012):
        for sy in (-d / 2 + 0.012, d / 2 - 0.012):
            p.box([sx, sy, h / 2], [0.024, 0.024, h], "k")
    levels = [0.08, 0.5, 0.92, 1.34, h - 0.02]
    for z in levels:
        p.box([0, 0, z], [w - 0.03, d - 0.03, 0.03], "o")
    for li, z in enumerate(levels[:-1]):
        z0 = z + 0.015

        x0 = -w / 2 + 0.17 if li % 2 == 0 else w / 2 - 0.17
        zz = z0
        for j in range(3 + li % 2):
            t = 0.035 + 0.01 * (j % 2)
            p.box([x0 + r.uniform(-0.01, 0.01), 0, zz + t / 2 + 0.001], [0.24 - 0.02 * j, 0.18, t], f"b{(li + j) % 5}")
            zz += t + 0.002
        xp = -x0
        for j, (pr, ph) in enumerate(((0.07, 0.2), (0.055, 0.13))):
            xx = xp + (-0.08 if j == 0 else 0.1) * (1 if li % 2 == 0 else -1)
            g = f"p{(li * 2 + j) % len(glaze)}"
            p.cyl([xx, 0, z0 + ph / 2 + 0.002], pr, ph, g, r2=pr * 0.75, n=24, sm=True)
            p.sph([xx, 0, z0 + ph * 0.42], pr * 1.08, g, sc=(1, 1, 0.8), sm=True)
    return p


def mag_rack3(M, w=0.52, h=0.98):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    covers = ["#b5482f", "#1f3b5a", "#d9a441", "#2e5e4e", "#efe8dc", "#8c3b2e", "#7a8c9e", "#c96f8c", "#3d3d3d"]
    for i, c in enumerate(covers):
        p.mat(f"m{i}", **{"rgb": B.rgb(c), "rough": 0.35})
    for sx in (-w / 2 + 0.01, w / 2 - 0.01):
        p.box([sx, 0.04, h / 2], [0.02, 0.02, h], "k")
        p.box([sx, -0.06, 0.15], [0.02, 0.22, 0.02], "k")
    for j, z in enumerate((0.3, 0.6, 0.9)):
        p.box([0, 0.04, z - 0.21], [w - 0.02, 0.02, 0.02], "k")
        p.box([0, -0.09, z - 0.25], [w - 0.02, 0.15, 0.015], "k")
        for i in range(3):
            p.box([-w / 3 + i * w / 3, -0.05, z - 0.115], [w / 3 - 0.025, 0.012, 0.26], f"m{(j * 3 + i) % len(covers)}")
    return p


def sculpture3(M, h=1.75):
    p = core.Parts()
    p.mat("pl", **M.paint("#f1efe9", 0.45))
    p.mat("br", **{"rgb": [0.55, 0.36, 0.2], "metal": 1.0, "rough": 0.3})
    p.mat("au", **{"rgb": [0.86, 0.68, 0.38], "metal": 1.0, "rough": 0.12})
    p.box([0, 0, 0.17], [0.55, 0.55, 0.34], "pl")
    n, z = 7, 0.344
    for i in range(n):
        sh = (h - 0.34 - 0.3) / n
        p.rbox([0.04 * math.sin(i * 0.9), 0.03 * math.cos(i * 0.9), z + sh / 2], [0.42 - 0.025 * i, 0.15, sh - 0.006], "br",
               r=0.03, rz=i * 0.38)
        z += sh
    p.sph([0, 0, z + 0.15], 0.15, "au", sm=True)
    return p


def forest_mural(M, w, h, seed=0):
    r = B.rnd("t5f_mural", seed)
    p = core.Parts()
    pat = {"kind": "mural", "cols": [B.rgb("#8fb6d8"), B.rgb("#e4ece8"), B.rgb("#5f8a66"), B.rgb("#f6ecc4")],
           "tile": [w, h], "seed": 7, "n": 4}
    p.mat("bg", pat=pat, rough=0.6)
    p.box([0, 0, h / 2], [w, 0.006, h], "bg")
    rows = ((0.30, 30, 0.55, ("#5d7f73", "#6b8c7e", "#56786b")),
            (0.17, 22, 0.95, ("#2f5638", "#3a6442", "#284b31")),
            (0.06, 14, 1.45, ("#1b3423", "#22402a", "#16291c")))
    for ri, (zb, n, th0, cols) in enumerate(rows):
        for ci, c in enumerate(cols):
            p.mat(f"t{ri}{ci}", **{"rgb": B.rgb(c), "rough": 0.85})
        y = -0.007 - 0.006 * ri
        for i in range(n):
            x = -w / 2 + (i + r.uniform(0.1, 0.9)) * w / n
            th = th0 * r.uniform(0.75, 1.25)
            tw = th * r.uniform(0.34, 0.42)
            if abs(x) + tw / 2 > w / 2 - 0.005:
                continue
            for tier, (fz, fw) in enumerate(((0.0, 1.0), (0.3, 0.75), (0.58, 0.45))):
                p.sph([x, y - 0.0015 * tier, h * zb + th * (fz + 0.22)], 1.0, f"t{ri}{i % 3}",
                      sc=(tw * fw / 2, 0.0012, th * 0.24))
    p.mat("gr", **{"rgb": B.rgb("#6f8f4e"), "rough": 0.9})
    p.box([0, -0.03, h * 0.04], [w - 0.004, 0.003, h * 0.08], "gr")
    return p


def cork_board(w, h):
    p = core.Parts()
    p.mat("ck", **{"acg": "acg:Cork002", "tile": [1.6, 1.6], "mul": B.rgb("#94653b"), "rough": 0.9})
    p.mat("fr", **{"rgb": B.rgb("#3a2a1e"), "rough": 0.6})
    p.box([0, 0, h / 2], [w, 0.012, h], "ck")
    for (cx, cz, sx, sz) in ((0, 0.015, w, 0.03), (0, h - 0.015, w, 0.03), (-w / 2 + 0.015, h / 2, 0.03, h - 0.064),
                             (w / 2 - 0.015, h / 2, 0.03, h - 0.064)):
        p.box([cx, -0.012, cz], [sx, 0.02, sz], "fr")
    return p


def geo_blocks(M, w, h):
    p = core.Parts()
    cols = ["#d9a441", "#1d6f73", "#b5482f", "#1f3b5a", "#efe8dc", "#e07b39"]
    for i, c in enumerate(cols):
        p.mat(f"c{i}", **{"rgb": B.rgb(c), "rough": 0.7})
    shapes = [("box", -0.28, 0.5, 0.44, 0.9, 0), ("box", 0.18, 0.32, 0.5, 0.52, 1), ("disc", 0.25, 0.62, 0.21, 0, 2),
              ("box", -0.05, 0.12, 0.9, 0.2, 3), ("disc", -0.33, 0.78, 0.14, 0, 5), ("box", 0.38, 0.8, 0.2, 0.36, 4),
              ("box", -0.4, 0.22, 0.18, 0.4, 2), ("disc", 0.0, 0.47, 0.11, 0, 4)]
    for i, (kind, fx, fz, a, b, c) in enumerate(shapes):
        y = -0.002 - 0.003 * i
        if kind == "box":
            p.box([fx * w, y, fz * h], [a * w, 0.003, b * h], f"c{c}")
        else:
            p.cyl([fx * w, y, fz * h], a * h, 0.003, f"c{c}", ax="y", n=40)
    return p


def pendant3(M, cct, r=0.3, shade_h=0.32, drop=0.55):
    p = core.Parts()
    p.mat("k", **M.metal("black"))
    p.mat("e", **M.emit(cct, 7.0, B.rgb("#f6e7c8")))
    p.mat("d", **M.emit(cct, 22.0))
    p.cyl([0, 0, shade_h + drop / 2], 0.006, drop, "k")
    p.cyl([0, 0, shade_h + drop + 0.015], 0.07, 0.03, "k")
    p.cyl([0, 0, shade_h / 2], r, shade_h, "e", n=40)
    p.cyl([0, 0, -0.004], r - 0.02, 0.008, "d", n=40)
    return p


def sconce3(M, cct, s=16.0):
    p = core.Parts()
    p.mat("m", **M.metal("brass"))
    p.mat("e", **M.emit(cct, s, B.rgb("#f6e2bf")))
    p.box([0, -0.01, 0.12], [0.09, 0.02, 0.24], "m")
    p.cyl([0, -0.08, 0.12], 0.012, 0.13, "m", ax="y")
    p.cyl([0, -0.16, 0.12], 0.085, 0.22, "e", n=28)
    return p


NIGHT = spec3.NIGHT


UPH_T5F = {k: dict(v) for k, v in spec3.UPH.items()}
UPH_T5F["Mustard Yellow"].update(col="#b39800", pillow="#cdb12a")

UPH_T5F["Cognac Leather"].update(col="#7f4520", pillow="#a0602f", rough=0.38)


SCANDI_BENCH_MUL = "#d3b88b"
SCONCE_OFF_MURAL = True
BENCH_LAYOUT = "aisle"
LARGE_ART = "f755682b7305"
WALL_WR = dict(spec3.WALL)
SEAT_WR = {"Circle Around a Table": dict(p="circle"), "Rows Along the Walls": dict(p="rows"),
           "Small Clusters": dict(p="clusters"), "Bench Rows": dict(p="benches"),
           "L-Shaped Sofa Corner": dict(p="lsofa")}
FLOOR_WR = {"Wood-look Vinyl Planks": dict(surface="acg:WoodFloor039"),
            "Carpet Tiles": dict(surface="acg:Carpet004", carpet3=True),
            "Polished Concrete": dict(surface="acg:Concrete030"),
            "Terrazzo": dict(surface="acg:Terrazzo013"),
            "Large Ceramic Tiles": dict(surface="acg:Tiles107", tiles=True),
            "Herringbone Wood": dict(surface="acg:WoodFloor034")}
LIGHT_WR = {
    "Bright Daylight": dict(spec3.LIGHT3["Bright Daylight"], hdri="reading_room"),
    "Cool Bright Overhead": dict(spec3.LIGHT3["Cool Bright Overhead"]),


    "Large Pendants": dict(cct=3000, W=80, win=0, wcct=6500, lamps=True, fx=["pendants3"], hdri="fireplace",
                           hdri_s=0.3, ev=-0.6, wb_r=0.0, backdrop=NIGHT),
    "Wall Sconces": dict(cct=2700, W=80, win=0, wcct=6500, lamps=True, fx=["sconces3"], hdri="fireplace", hdri_s=0.3,
                         ev=0.2, backdrop=NIGHT),
    "Hidden Cove Glow": dict(spec3.LIGHT3["Hidden Cove Glow"]),
}
WALLDECO_WR = {"One Large Painting": dict(kind="large"), "Landscape Photo Mural": dict(kind="mural"),
               "Geometric Colour Blocks": dict(kind="geo"), "Living Green Wall": dict(kind="green"),
               "Gallery Cluster": dict(kind="cluster")}
ACCESS_WR = {"Magazine Racks": dict(kind="racks"), "Statement Sculpture": dict(kind="sculpture"),
             "Side Tables": dict(kind="tables"), "Digital Info Screen": dict(kind="screen"),
             "Pottery & Books Shelf": dict(kind="shelf")}
ACOUSTIC_WR = {"Fabric Panels": dict(kind="fabric"), "Wood Slats": dict(kind="slats"), "Plain Wall": dict(kind="plain"),
               "Cork Wall": dict(kind="cork")}
WINDOW_WR = {k: spec3.WINDOW3[k] for k in ("Sheer Curtains", "Linen Side Panels", "Venetian Blinds",
                                           "Bamboo Roman Shades", "Wooden Shutters")}
FELT = ("#6e7f86", "#7d8e95")

spec3.SPEC[ROOM] = {
    "furniture_style": ("fstyle", spec3.KIT),
    "wall_color": ("wallcol", WALL_WR),
    "upholstery": ("uphol", UPH_T5F),
    "seating_layout": ("wrseat3", SEAT_WR),
    "flooring_type": ("floor3", FLOOR_WR),
    "lighting_scheme": ("light3", LIGHT_WR),
    "wall_decoration": ("walldeco3", WALLDECO_WR),
    "accessory_theme": ("access3", ACCESS_WR),
    "acoustic_treatment": ("acoustic3", ACOUSTIC_WR),
    "window_treatment": ("window3", WINDOW_WR),
}
spec3.JEV_ALIAS[ROOM] = {}
spec3.ROOM_FIXED[ROOM] = {"fwall": ("Fixed", None), "decor3": ("Fixed", dict(spec3.DECOR3["Bare Surfaces"]))}
spec3.EXPOSURE[ROOM] = 0.0


DECO_S = (4.2, 6.6)
STRIP_S = 3.7
ACOU_S = (0.9, 3.25)
DESK_X, DESK_Y = 4.6, 4.21


def _put(R, parts, base, typ, x, y, yaw, z=0.0, top=False, **kw):
    o = R.put(R.proc(parts, base, typ, x, y, yaw, z, **kw))
    if o is not None and top:
        R.tops.append(dict(R.top_of(o), id=o["id"]))
    return o


def _first_xy(R, parts, base, typ, spots, top=False, **kw):
    o = R.first([R.proc(parts, base, typ, x, y, yaw, **kw) for (x, y, yaw) in spots])
    if o is not None and top:
        R.tops.append(dict(R.top_of(o), id=o["id"]))
    return o


def _chair(R, x, y, yaw, base="chair"):
    return _put(R, chair3(R.P, R.M), base, "chair", x, y, yaw)


def acoustic(R):
    kind = R.P.kind["acoustic3"][2]["kind"]
    s0, s1 = ACOU_S
    M, H = R.M, R.H
    if kind == "fabric":
        felt = lambda c: M.fabric(c, "felt", 0.5)
        p = B.panel_grid(M, s1 - s0 - 0.04, H - 0.25, list(FELT) + [FELT[1], FELT[0]], 3, 3, depth=0.05, gap=0.035,
                         mat_fn=felt)
        R.put(R.proc_wall(p, "acoustic_panel", "wall_panel", 2, (s0 + s1) / 2, z=0.12, gap=0.002, layer="skin",
                          placement="wall_mounted"))
    elif kind == "slats":
        mat = {"acg": "acg:Wood048", "tile": [0.6, 0.6], "rough": 0.55}
        R.put(R.proc_wall(_slats(mat, s1 - s0 - 0.02, H - 0.01), "slat_wall", "wall_panel", 2, (s0 + s1) / 2, gap=0.001,
                          placement="wall_mounted", layer="skin"))
    elif kind == "cork":
        R.put(R.proc_wall(cork_board(s1 - s0 - 0.04, H - 0.25), "cork_wall", "wall_panel", 2, (s0 + s1) / 2, z=0.12,
                          gap=0.002, layer="skin", placement="wall_mounted"))


def reception(R):
    P, M = R.P, R.M
    o = _put(R, reception3(P, M), "reception", "reception_desk", DESK_X, DESK_Y, 0.0)
    _put(R, chair3(P, M, 0.56, 0.58, 0.47, 0.84), "staff_chair", "chair", DESK_X + 0.35, R.D - 0.33, 0.0)
    return o


SEAT_VALUES = {
    "form": ("circle", "walls", "clusters", "rows", "corner", "facing", "back_to_back", "scatter"),
    "seat": ("chairs", "benches", "sofas"),
    "n": ("few", "medium", "many"),
    "group": ("mixed", "2", "3", "4"),
    "walls": ("both", "back", "left"),
    "face": ("centre", "desk", "window", "door"),
    "table": ("centre", "side", "none"),
    "angle": ("straight", "angled"),
}
SEAT_KEYS = tuple(SEAT_VALUES)
GEO_KEYS = SEAT_KEYS
_P0 = dict(group="mixed", walls="both", face="centre", angle="straight")
SEAT_PRESET = {
    "circle": dict(_P0, form="circle", seat="chairs", n="medium", table="centre"),
    "rows": dict(_P0, form="walls", seat="chairs", n="medium", table="none"),
    "clusters": dict(_P0, form="clusters", seat="chairs", n="medium", table="side"),
    "benches": dict(_P0, form="rows", seat="benches", n="many", face="desk", table="none"),
    "lsofa": dict(_P0, form="corner", seat="sofas", n="medium", walls="back", table="centre"),
}
NI = {"few": 0, "medium": 1, "many": 2}
SEAT_L = {"chairs": 0.6, "benches": 1.2, "sofas": 1.5}
SEAT_D = {"chairs": 0.62, "benches": 0.46, "sofas": 0.85}
CIRCLE_C, FACE_C = (2.45, 2.25), (2.3, 2.6)
CLUSTER_C = ((1.5, 3.95), (3.55, 2.3), (1.45, 1.75), (3.2, 0.95))
GROUP = {"2": (2, 0.0, 0.62), "3": (3, PI / 2, 0.78), "4": (4, PI / 4, 0.8)}
MIXED = ("3", "4", "2", "3")
WALL_N = {
    "chairs": {"both": ((2, 3), (3, 5), (4, 5)), "back": ((2, 0), (3, 0), (4, 0)), "left": ((0, 3), (0, 5), (0, 6))},
    "benches": {"both": ((1, 1), (2, 2), (2, 3)), "back": ((1, 0), (2, 0), (2, 0)), "left": ((0, 2), (0, 3), (0, 3))},
    "sofas": {"both": ((1, 1), (1, 2), (2, 2)), "back": ((1, 0), (2, 0), (2, 0)), "left": ((0, 1), (0, 2), (0, 2))}}
CORNER_ARMS = {"few": (1.9, 1.6), "medium": (2.3, 1.9), "many": (2.8, 2.3)}
CORNER_N = {"back": ((2, 1), (3, 1), (4, 2)), "left": ((1, 2), (1, 3), (2, 4)), "both": ((2, 2), (3, 3), (4, 4))}
FACE_N = {"chairs": ((2, 0.6), (3, 0.6), (4, 0.6)), "benches": ((1, 1.2), (1, 1.8), (2, 1.2)),
          "sofas": ((1, 1.5), (1, 2.1), (2, 1.5))}
SCATTER = ((1.05, 4.25), (2.35, 3.35), (1.15, 2.55), (3.35, 2.45), (2.25, 1.55), (1.0, 1.0), (3.3, 0.95), (2.7, 4.45))
JITTER = (0.35, -0.5, 0.2, -0.3, 0.55, -0.15, 0.4, -0.45)
SCATTER_N = {"chairs": (4, 6, 8), "benches": (2, 3, 4), "sofas": (2, 3, 4)}
SCATTER2 = ((1.35, 4.25), (3.05, 2.75), (1.3, 1.85), (2.9, 0.95))


def _box(x0, x1, y0, y1):
    return {"id": "walkway", "x": (x0 + x1) / 2, "y": (y0 + y1) / 2, "yaw": 0.0, "z": 0.0,
            "size": [x1 - x0, y1 - y0, 2.5]}


WALKWAY = (_box(4.6, 6.8, 0.0, 3.85), _box(3.6, 4.6, 3.35, 3.85))


def _r05(v):
    return round(v / 0.05) * 0.05


def _ok(R, cam, o, name) -> list:
    PL.clear_keepouts(R, o)
    f = PL.hard_fails(R, cam, o, name)
    if any(core.overlap(o, k, 0.01) for k in WALKWAY):
        f.append(f"{name}:walkway")
    return f


class _Put:

    def __init__(self, R, preset):
        self.R, self.preset, self.fails, self.seats, self.groups = R, preset, [], [], []
        self.cam = view.EyeCam(R.sh) if preset is None else None

    def __call__(self, parts, base, typ, x, y, yaw, name, top=False, is_seat=False, **kw):
        R = self.R
        o = R.proc(parts, base, typ, x, y, yaw, 0.0, **kw)
        if self.preset is None:
            f = _ok(R, self.cam, o, name)
            if f:
                self.fails += f
                return None
        o = R.put(o)
        if o is None:
            self.fails.append(name)
            return None
        if top:
            R.tops.append(dict(R.top_of(o), id=o["id"]))
        if is_seat:
            self.seats.append(o)
        return o


def _piece(R, seat, L=None):
    P, M = R.P, R.M
    if seat == "chairs":
        return chair3(P, M), "chair", "chair"
    if seat == "benches":
        return bench3(P, M, L or 1.2, 0.46, 0.46), "bench", "bench"
    L = L or 1.5
    return chair3(P, M, L, 0.85, 0.44, 0.84, n=2 if L < 1.9 else 3), "sofa", "sofa"


def _circle(R, lp, put):
    P, M = R.P, R.M
    cx, cy = CIRCLE_C
    seat, tab, ang = lp["seat"], lp["table"], lp["angle"] == "angled"
    if tab == "centre":
        put(round_table3(P, M, 0.5, 0.42), "round_table", "coffee_table", cx, cy, 0.0, "table", top=True)
    if seat == "chairs":
        k = (6, 8, 10)[NI[lp["n"]]]
        a0, rs = (0.0 if ang else PI / k), 1.3
        for i in range(k):
            a = a0 + i * PI / (k / 2)
            x, y = cx + 1.3 * math.cos(a), cy + 1.3 * math.sin(a)
            put(chair3(P, M), "chair", "chair", x, y, B.yaw_to(x, y, cx, cy), "chair", is_seat=True)
        sides = [a0 + (i + 0.5) * PI / (k / 2) for i in range(0, k, 2)]
    else:
        k = (2, 3, 4)[NI[lp["n"]]]
        r = 0.5 + 0.45 + SEAT_D[seat] / 2
        sides, rs = [], r * 1.25
        for a in (PI / 2, 3 * PI / 2, PI, 0.0)[:k]:
            a += PI / 4 if ang else 0.0
            x, y = cx + r * math.cos(a), cy + r * math.sin(a)
            put(*_piece(R, seat), x, y, B.yaw_to(x, y, cx, cy), seat, is_seat=True)
            sides.append(a + PI / 4)
    if tab == "side":
        for a in sides:
            x, y = cx + rs * math.cos(a), cy + rs * math.sin(a)
            put(kit3.side_table(P, M, 0.44, 0.5), "side_table", "side_table", x, y, B.yaw_to(x, y, cx, cy), "side_table",
                top=True)
    put.groups.append((cx, cy))


def _walls(R, lp, put):
    P, M, D = R.P, R.M, R.D
    seat, tab = lp["seat"], lp["table"]
    nb, nl = WALL_N[seat][lp["walls"]][NI[lp["n"]]]
    L, d = SEAT_L[seat], SEAT_D[seat]
    ch = seat == "chairs"
    pb, pl = (0.67, 0.7) if ch else (L + 0.1, L + 0.1)
    a2, a3 = (0.75, 1.15) if ch else (0.45 + L / 2, 0.85 + L / 2)
    yb, xl = (D - 0.33, 0.37 + 0.31) if ch else (D - 0.02 - d / 2, 0.37 + d / 2)
    for i in range(nb):
        put(*_piece(R, seat), a2 + i * pb, yb, 0.0, seat, is_seat=True)
    for i in range(nl):
        put(*_piece(R, seat), xl, a3 + i * pl, PI / 2, seat, is_seat=True)
    if tab == "centre":
        x, y, yaw = (1.9, D - 1.25, 0.0) if nb else (xl + d / 2 + 0.75, a3 + (nl - 1) * pl / 2, PI / 2)
        put(kit3.coffee_table(P, M, 1.0, 0.56, 0.42), "coffee_table", "coffee_table", x, y, yaw, "table", top=True)
    elif tab == "side":
        if nb:
            put(kit3.side_table(P, M, 0.44, 0.5), "side_table", "side_table", a2 + (nb - 1) * pb + L / 2 + 0.3, D - 0.27,
                0.0, "side_table", top=True)
        if nl:
            put(kit3.side_table(P, M, 0.44, 0.5), "side_table", "side_table", 0.37 + 0.25, a3 - L / 2 - 0.3, PI / 2,
                "side_table", top=True)
    put.groups.append((2.4, 2.8))


def _clusters(R, lp, put):
    P, M = R.P, R.M
    seat, tab, ang = lp["seat"], lp["table"], lp["angle"] == "angled"
    for j in range(NI[lp["n"]] + 2):
        gx, gy = CLUSTER_C[j]
        n, a0, rr = GROUP[MIXED[j] if lp["group"] == "mixed" else lp["group"]]
        if ang:
            a0 += PI / 4
        if tab == "side":
            put(kit3.side_table(P, M, 0.44, 0.5), "side_table", "side_table", gx, gy, 0.0, "side_table", top=True)
        elif tab == "centre":
            put(round_table3(P, M, 0.36, 0.42), "round_table", "coffee_table", gx, gy, 0.0, "table", top=True)
            rr += 0.12
        if seat != "chairs":
            rr = (0.25 if tab != "none" else 0.05) + 0.15 + SEAT_D[seat] / 2
            if n == 2:
                a0 = PI / 2 + (PI / 4 if ang else 0.0)
        for i in range(n):
            a = a0 + i * 2 * PI / n
            x, y = gx + rr * math.cos(a), gy + rr * math.sin(a)
            put(*_piece(R, seat), x, y, B.yaw_to(x, y, gx, gy), seat, is_seat=True)
        put.groups.append((gx, gy))


def _rows(R, lp, put):
    P, M = R.P, R.M
    seat, face = lp["seat"], lp["face"]
    if put.preset == "benches" and BENCH_LAYOUT != "aisle":
        for y in (0.95, 1.85, 2.75, 3.65):
            put(bench3(P, M, 2.8, 0.46, 0.46), "bench", "bench", 1.85, y, PI, "bench", is_seat=True)
        return
    k = NI[lp["n"]] + 2
    pr = 1.1 if seat == "sofas" else 0.9
    slots = (-0.33, 0.33) if seat == "chairs" else (0.0,)
    tilt = PI / 4 if lp["angle"] == "angled" else 0.0
    if face == "window":
        for x in [1.0 + pr * i for i in range(k)]:
            for c in (1.5, 3.3):
                for s in slots:
                    put(*_piece(R, seat), x, c + s, -PI / 2 + tilt, seat, is_seat=True)
    else:
        yaw = 0.0 if face == "door" else PI
        for y in [3.7 - pr * (3 - i) for i in range(4)][4 - k:]:
            for c in (1.1, 2.9):
                for s in slots:
                    put(*_piece(R, seat), c + s, y, yaw + tilt, seat, is_seat=True)
    put.groups.append((2.0, 2.3))


def _lsofa(P, M, Wl, Dl, sd=0.85):
    run1 = chair3(P, M, Wl, sd, 0.44, 0.84, arms=("R",), n=3 if Wl >= 1.8 else 2)
    shift(run1, 0, Dl / 2 - sd / 2, 0)
    run2 = chair3(P, M, Dl - sd, sd, 0.44, 0.84, arms=("L",), n=1 if Dl - sd < 1.2 else 2)
    rot90(run2)
    shift(run2, -Wl / 2 + sd / 2, -sd / 2, 0)
    L = merge(run1, run2)
    cb = core.Parts()
    cb.mat("u", **L.mats["u"])
    cb.rbox([-Wl / 2 + 0.07 + 0.06, Dl / 2 - sd / 2 - 0.045, 0.44 + 0.2], [0.12, sd - 0.25, 0.36], "u", r=0.04)
    return merge(L, cb)


def _corner(R, lp, put):
    P, M, D = R.P, R.M, R.D
    seat, tab, i = lp["seat"], lp["table"], NI[lp["n"]]
    so = None
    if seat == "sofas":
        lo, sh = CORNER_ARMS[lp["n"]]
        Wl, Dl = {"back": (lo, sh), "left": (sh, lo), "both": (lo, lo)}[lp["walls"]]
        sd = 0.85
        so = put(_lsofa(P, M, Wl, Dl, sd), "sectional", "sofa", 0.37 + Wl / 2, D - 0.02 - Dl / 2, 0.0, "sofa",
                 is_seat=True)
        x0, x1, y0, y1 = 0.37 + sd, 0.37 + Wl, D - 0.02 - Dl, D - 0.02 - sd
    elif seat == "chairs":
        na, nb = CORNER_N[lp["walls"]][i]
        for j in range(na):
            put(chair3(P, M), "chair", "chair", 0.75 + j * 0.67, D - 0.33, 0.0, "chair", is_seat=True)
        for j in range(nb):
            put(chair3(P, M), "chair", "chair", 0.68, 4.4 - j * 0.7, PI / 2, "chair", is_seat=True)
        x0, x1, y0, y1 = 0.99, max(1.9, 0.45 + na * 0.67), min(3.3, 4.1 - (nb - 1) * 0.7), D - 0.64
    else:
        Lb = (1.2, 1.6, 2.0)[i]
        put(bench3(P, M, Lb, 0.46, 0.46), "bench", "bench", 0.45 + Lb / 2, D - 0.25, 0.0, "bench", is_seat=True)
        put(bench3(P, M, Lb, 0.46, 0.46), "bench", "bench", 0.6, D - 0.53 - Lb / 2, PI / 2, "bench", is_seat=True)
        x0, x1, y0, y1 = 0.83, 0.45 + Lb, D - 0.53 - Lb, D - 0.48
    if tab == "centre":
        nest = {"nest": [so["id"]]} if so else {}
        put(kit3.coffee_table(P, M, 1.0, 0.56, 0.42), "coffee_table", "coffee_table", _r05((x0 + x1) / 2),
            _r05((y0 + y1) / 2), 0.0, "table", top=True, **nest)
    elif tab == "side":
        put(kit3.side_table(P, M, 0.44, 0.5), "side_table", "side_table", x1 + 0.3, D - 0.27, 0.0, "side_table", top=True)
    put.groups.append(((x0 + x1) / 2, (y0 + y1) / 2))


def _two_rows(R, lp, put, back=False):
    P, M = R.P, R.M
    seat, tab = lp["seat"], lp["table"]
    cnt, Lp = FACE_N[seat][NI[lp["n"]]]
    cx, cy = FACE_C
    h = (0.04 if back else (1.0 if tab == "centre" else 0.8)) / 2 + SEAT_D[seat] / 2
    offs = [(j - (cnt - 1) / 2) * (Lp + 0.1) for j in range(cnt)]
    along_y = lp["face"] == "window"
    for side in (1, -1):
        for o in offs:
            if along_y:
                x, y, yaw = cx + side * h, cy + o, (-PI / 2 if side == 1 else PI / 2)
            else:
                x, y, yaw = cx + o, cy + side * h, (0.0 if side == 1 else PI)
            put(*_piece(R, seat, Lp), x, y, yaw + (PI if back else 0.0), seat, is_seat=True)
    run = cnt * (Lp + 0.1) - 0.1
    if tab == "centre" and not back:
        put(kit3.coffee_table(P, M, min(1.6, run - 0.2), 0.56, 0.42), "coffee_table", "coffee_table", cx, cy,
            PI / 2 if along_y else 0.0, "table", top=True)
    elif tab != "none":
        for side in (1, -1):
            e = side * (run / 2 + 0.3)
            put(kit3.side_table(P, M, 0.44, 0.5), "side_table", "side_table", cx if along_y else cx + e,
                cy + e if along_y else cy, 0.0, "side_table", top=True)
    put.groups.append((cx, cy))


def _scatter(R, lp, put):
    P, M = R.P, R.M
    seat, tab = lp["seat"], lp["table"]
    k = SCATTER_N[seat][NI[lp["n"]]]
    if tab == "centre":
        put(round_table3(P, M, 0.45, 0.42), "round_table", "coffee_table", FACE_C[0], FACE_C[1], 0.0, "table", top=True)
    for j in range(k):
        x, y = SCATTER[j] if seat == "chairs" else SCATTER2[j]
        yaw = B.yaw_to(x, y, FACE_C[0], FACE_C[1])
        if lp["angle"] == "angled":
            yaw = round((yaw - PI / 4) / (PI / 2)) * (PI / 2) + PI / 4
        else:
            yaw += JITTER[j]
        o = put(*_piece(R, seat), x, y, yaw, seat, is_seat=True)
        if tab == "side" and o is not None:
            sx, sy = PL.local(o, o["size"][0] / 2 + 0.3, 0.0)
            put(kit3.side_table(P, M, 0.44, 0.5), "side_table", "side_table", sx, sy, o["yaw"], "side_table", top=True)
    put.groups.append(FACE_C)


FORMS = {"circle": _circle, "walls": _walls, "clusters": _clusters, "rows": _rows, "corner": _corner,
         "facing": lambda R, lp, put: _two_rows(R, lp, put, False),
         "back_to_back": lambda R, lp, put: _two_rows(R, lp, put, True), "scatter": _scatter}


def _preset_hints(R, lay):
    if lay == "circle":
        cx, cy = CIRCLE_C
        R.focus = [(cx, cy)]
        R.pend3 = [(cx - 0.55, cy - 0.3), (cx + 0.55, cy + 0.3)]
        R.acc_spots = [(0.62, 4.75, 0.6), (4.45, 3.3, -0.9), (0.75, 1.05, 0.4), (3.6, 0.85, 0.0)]
    elif lay == "rows":
        R.focus = [(2.4, 2.8)]
        R.pend3 = [(1.5, 3.4), (2.6, 2.1)]
        R.acc_spots = [(0.25, 4.7, PI / 2), (1.9, 3.2, 0.0), (1.9, 1.7, 0.0), (3.6, 1.0, 0.0)]
    elif lay == "clusters":
        R.focus = [(2.4, 2.8)]
        R.pend3 = [(1.5, 3.95), (3.55, 2.3), (1.45, 1.75)]
        R.acc_spots = [(0.45, 4.8, 0.6), (2.85, 3.45, 0.0), (0.55, 2.7, PI / 2), (4.7, 3.5, -0.6)]
    elif lay == "benches":
        R.focus = [(1.9, 2.3)]
        R.pend3 = [(1.25, 2.3), (2.55, 2.3)]
        R.acc_spots = [(0.62, 4.75, 0.6), (2.3, 4.35, 0.0), (3.75, 1.3, -PI / 2), (3.75, 2.6, -PI / 2)]
    else:
        R.focus = [(1.9, 4.1)]
        R.pend3 = [(1.45, 4.35), (2.35, 3.8)]
        R.acc_spots = [(3.0, 3.75, 0.0), (0.6, 2.9, PI / 2), (2.0, 2.6, 0.0), (3.4, 2.0, 0.0)]


def _general_hints(R, lp, put):
    s = put.seats
    fx, fy = (sum(o["x"] for o in s) / len(s), sum(o["y"] for o in s) / len(s)) if s else (2.4, 2.8)
    R.focus = [(round(fx, 4), round(fy, 4))]
    g = put.groups
    R.pend3 = list(g[:3]) if len(g) >= 2 else [(round(fx - 0.55, 4), round(fy, 4)), (round(fx + 0.55, 4), round(fy, 4))]
    sp = []
    for o in s:
        for sgn in (1, -1):
            x, y = PL.local(o, sgn * (o["size"][0] / 2 + 0.3), 0.0)
            sp.append((round(x, 4), round(y, 4), o["yaw"]))
    R.acc_spots = sp + [(x, y, 0.0) for (x, y) in PL.floor_spots(R)]


def _arrange(R, lp, preset=None):
    put = _Put(R, preset)
    FORMS[lp["form"]](R, lp, put)
    if preset:
        _preset_hints(R, preset)
    else:
        _general_hints(R, lp, put)
    return put.fails


def _setup(R2):
    hints(R2)
    reception(R2)


SPACE = PL.LayoutSpace(values=SEAT_VALUES, geo_keys=GEO_KEYS, presets=SEAT_PRESET, arrange=_arrange,
                       keep=("sheer_closed3", "curtain_extra3", "lamps_placed3", "vase_spots3", "plant_spots"),
                       setup=_setup, kinds=("form", "seat", "table"),


                       counts=(("n", lambda b, P, v: not (b["form"] == "corner" and b["seat"] != "chairs")),
                               ("group", "form", ("clusters",)),
                               ("walls", lambda b, P, v: b["form"] == "walls" or (b["form"] == "corner" and
                                                                                  b["seat"] == "chairs"))))


ACCESS_VALUES = {"kind": ("racks", "sculpture", "tables", "screen", "shelf", "plants", "lamps", "none"),
                 "n": ("1", "2", "3", "4"), "place": ("wall", "seats", "corners")}
CORNER_SPOTS = ((0.5, 4.9, 0.6), (3.3, 5.0, 0.0), (0.5, 0.5, 0.9), (3.9, 0.55, 0.0))


def _access_open(R, raw):
    P, M = R.P, R.M
    kind, n, place = raw["kind"], int(raw["n"]), raw["place"]
    cam = view.EyeCam(R.sh)
    if kind == "none":
        return
    if kind == "screen":
        R.put(R.proc_wall(info_screen(M), "info_screen", "screen", 2, STRIP_S, z=0.95, gap=0.01,
                          placement="wall_mounted"))
        return
    if kind == "shelf":
        k = 0
        for (w, s) in ((2, STRIP_S), (3, 0.5), (3, R.D - 0.45)):
            if k >= n:
                break
            o = R.proc_wall(pottery_shelf(M, seed=P.seed + k), "pottery_shelf", "bookshelf", w, s, gap=0.02)
            if not _ok(R, cam, o, "shelf") and R.put(o) is not None:
                k += 1
        return
    wall = [R.wall_xy(2, STRIP_S, 0.3, 0.03), R.wall_xy(3, 0.5, 0.3, 0.03), R.wall_xy(3, R.D - 0.35, 0.3, 0.03)]
    seats, corners = list(getattr(R, "acc_spots", [])), list(CORNER_SPOTS)
    spots = {"wall": wall + seats + corners, "seats": seats + corners + wall, "corners": corners + seats + wall}[place]
    if kind == "plants":
        keep = R.plant_spots
        R.plant_spots = [(x, y) for (x, y, _) in spots]
        floor_plants(R, n, big=True)
        R.plant_spots = keep
        return
    lit = bool(P.lighting["lamps_on"])
    k = 0
    for (x, y, yaw) in spots:
        if k >= n:
            break
        if kind == "racks":
            parts, base, typ = mag_rack3(M), "mag_rack", "magazine_rack"
        elif kind == "sculpture":
            parts, base, typ = sculpture3(M), "floor_sculpture", "sculpture"
        elif kind == "tables":
            parts, base, typ = kit3.side_table(P, M, 0.45, 0.52), "side_table", "side_table"
        else:
            parts, base, typ = B.glow_lamp(M, "floor", lit, P.metal, cct=P.light.get("lamp_cct", 2400),
                                           s=4.0 * P.light.get("lamp_s", 1.0)), "floor_lamp", "floor_lamp"
        o = R.proc(parts, base, typ, x, y, yaw)
        if not _ok(R, cam, o, kind) and R.put(o) is not None:
            k += 1
            if kind == "tables":
                R.tops.append(dict(R.top_of(o), id=o["id"]))


STYLE_VALUES = {"frame": ("scandi", "industrial", "midcentury", "traditional", "rattan", "contemporary", "artdeco",
                          "painted"),
                "tone": ("kit", "pale", "oak", "walnut", "mahogany", "black", "white"),
                "trim": ("kit", "black", "brass", "chrome", "steel")}
FRAME_KIT = {"scandi": "Scandinavian", "industrial": "Industrial", "midcentury": "Mid-Century Modern",
             "traditional": "Traditional", "rattan": "Rattan & Cane", "contemporary": "Contemporary",
             "painted": "Scandinavian"}
ARTDECO = dict(kit="artdeco", wood="acg:Wood067", rough=0.06, metal="brass", styles={"art_deco_glam": 1.0},
               materials={"wood": 0.5, "metal": 0.5})
TONE = {"pale": dict(wood="acg:Wood050", rough=0.5, wood_mul="#d3b88b"), "oak": dict(wood="acg:Wood049", rough=0.55),
        "walnut": dict(wood="acg:Wood092", rough=0.35, wood_mul="#78482a"), "mahogany": dict(wood="acg:Wood067", rough=0.2),
        "black": dict(wood="acg:Wood067", rough=0.15, wood_mul="#2e2926"),
        "white": dict(wood="acg:Wood050", rough=0.45, wood_mul="#f4efe6")}


def _style(P):
    raw = P.kind["fstyle"][2]
    if "frame" not in raw or P.kit.get("ch2"):
        return
    f = raw["frame"]
    k = dict(ARTDECO) if f == "artdeco" else dict(spec3.KIT[FRAME_KIT[f]])
    if f == "painted":
        hx = raw.get("hex") or "#f2f0eb"
        k.update(paint=hx, wood_mul=hx)
    elif raw.get("tone", "kit") != "kit":
        k.update(TONE[raw["tone"]])
    if raw.get("trim", "kit") != "kit":
        k["metal"] = raw["trim"]
    k.update(name=P.kit.get("name"), ch2=True)
    P.kit, P.metal = k, k["metal"]


def wall_decoration(R):
    kind = R.P.kind["walldeco3"][2]["kind"]
    M = R.M
    s0, s1 = DECO_S
    sc, span = (s0 + s1) / 2, s1 - s0
    if kind == "large":

        a = fixed_asset("painting", LARGE_ART)
        k = 1.85 / a["size_w_m"]
        R.put(R.asset_wall(a, "art", 2, sc, gap=0.02, scale=k, z=1.05, placement="wall_mounted"))
    elif kind == "mural":
        m0, m1 = s0 - 0.05, R.W - 0.02
        R.put(R.proc_wall(forest_mural(M, m1 - m0, R.H - 0.02), "photo_mural", "wall_panel", 2, (m0 + m1) / 2, z=0.01,
                          gap=0.002, layer="skin", placement="wall_mounted"))
    elif kind == "geo":
        R.put(R.proc_wall(geo_blocks(M, span - 0.05, 1.75), "geo_blocks", "wall_panel", 2, sc, z=0.9, gap=0.002,
                          layer="skin", placement="wall_mounted"))
    elif kind == "green":
        R.put(R.proc_wall(B.green_wall(M, span - 0.3, 1.6, 5), "green_wall", "green_wall", 2, sc, z=1.05, gap=0.005,
                          placement="wall_mounted"))
    else:
        cols, rows = 4, 3
        cw = (span - 0.1) / cols
        for i in range(cols * rows):
            r_, c_ = divmod(i, cols)
            w = cw * (0.78 if i % 3 else 0.86)
            h = 0.34 if i % 2 else 0.4
            R.put(R.proc_wall(_painting(R, w, h, i, ("black", "wood", "white")[i % 3]), "art", "painting", 2,
                              s0 + 0.05 + cw * (c_ + 0.5), z=1.12 + r_ * 0.48 + (0.4 - h) / 2, gap=0.02,
                              placement="wall_mounted"))


def accessories(R):
    P, M = R.P, R.M
    if any(k in P.kind["access3"][2] for k in ("n", "place")):
        return _access_open(R, P.kind["access3"][2])
    kind = P.kind["access3"][2]["kind"]
    spots = list(getattr(R, "acc_spots", []))
    if kind == "screen":
        R.put(R.proc_wall(info_screen(M), "info_screen", "screen", 2, STRIP_S, z=0.95, gap=0.01,
                          placement="wall_mounted"))
    elif kind == "shelf":
        R.put(R.proc_wall(pottery_shelf(M, seed=P.seed), "pottery_shelf", "bookshelf", 2, STRIP_S, gap=0.02))
    elif kind == "sculpture":
        x, y, _ = R.wall_xy(2, STRIP_S, 0.55, 0.12)
        _first_xy(R, sculpture3(M), "floor_sculpture", "sculpture",
                  [(x, y, 0.0)] + [(sx, sy, 0.0) for (sx, sy, _) in spots])
    elif kind == "racks":
        n = 0
        x, y, _ = R.wall_xy(2, STRIP_S, 0.3, 0.03)
        for (sx, sy, yaw) in [(x, y, 0.0)] + spots:
            if n >= 3:
                break
            if _put(R, mag_rack3(M), "mag_rack", "magazine_rack", sx, sy, yaw) is not None:
                n += 1
    elif kind == "tables":
        n = 0
        for (sx, sy, yaw) in spots + [(3.1, 5.05, 0.0), (0.6, 2.5, 0.0)]:
            if n >= 4:
                break
            if _put(R, kit3.side_table(P, M, 0.45, 0.52), "side_table", "side_table", sx, sy, yaw, top=True) is not None:
                n += 1


def _post(R, room):
    P, M = R.P, R.M
    fx = P.fx_kinds
    cct = P.lighting["ceiling_cct_K"]
    if "pendants3" in fx:
        for (x, y) in getattr(R, "pend3", [(R.W / 2, R.D / 2)]):
            p = pendant3(M, cct)
            lo, hi = p.bbox()
            R.put(R.proc(p, "pendant", "ceiling_lamp", x, y, 0.0, R.H - (hi[2] - lo[2]) - 0.005, layer="ceiling",
                         placement="ceiling"))
    if "sconces3" in fx:
        spots = [(2, 6.62, 1.85), (2, 4.16, 1.9), (2, 3.25, 1.9), (2, 1.0, 1.9), (3, 0.55, 1.75)]
        mur = [o for o in R.objs if str(o["id"]).startswith("photo_mural")]
        if SCONCE_OFF_MURAL and mur:
            x0, x1 = mur[0]["x"] - mur[0]["size"][0] / 2, mur[0]["x"] + mur[0]["size"][0] / 2
            spots = [t for t in spots if not (t[0] == 2 and x0 - 0.12 <= R.W - t[1] <= x1 + 0.12)]
            if not any(str(o["id"]).startswith("curtain") for o in R.objs):
                spots.append((3, 2.9, 1.85))
        for (w, s, z) in spots:
            for dz in (0.0, 0.25):
                if R.put(R.proc_wall(sconce3(M, cct), "sconce", "wall_lamp", w, s, z=z + dz, gap=0.005,
                                     placement="wall_mounted", ko_ok=True)) is not None:
                    break


def waiting_room(R):
    hints(R)
    P = R.P
    _style(P)
    R.front_fill3 = lambda _R: None
    R.sheer_closed3 = True
    R.curtain_extra3 = 0.3
    R.lamps_placed3 = True
    R.vase_spots3 = []
    R.plant_spots = [(0.55, 4.8), (3.1, 5.0)]
    if P.kind["floor3"][2].get("carpet3"):
        base = [0.47, 0.47, 0.46]
        pat = {"kind": "carpet_tile", "cols": [base, [c * 0.86 for c in base], [c * 0.55 for c in base]],
               "tile": [1.0, 1.0], "n": 2, "stripes": 14}
        R.put(R.proc(B.floor_skin({"pat": pat, "rough": 0.92}, R.W - 0.02, R.D - 0.02), "floor_cover", "floor_skin",
                     R.W / 2, R.D / 2, 0.0, layer="floor"))
    acoustic(R)
    reception(R)

    raw = P.kind["wrseat3"][2]
    PL.place(R, SPACE, raw, raw["p"])
    wall_decoration(R)
    accessories(R)
    R.post3 = _post


DIV_KEYS = {"circle": ("seat", "n", "table", "angle"), "walls": ("seat", "n", "walls", "table"),
            "clusters": ("seat", "n", "group", "table", "angle"), "rows": ("seat", "n", "face", "angle"),
            "corner": ("seat", "n", "walls", "table"), "facing": ("seat", "n", "face", "table"),
            "back_to_back": ("seat", "n", "face", "table"), "scatter": ("seat", "n", "table", "angle")}


def diversity_plans():
    out = []
    for form, keys in DIV_KEYS.items():
        vals = []
        for k in keys:
            v = SEAT_VALUES[k]
            if k == "face":
                v = ("desk", "window") if form in ("facing", "back_to_back") else ("desk", "window", "door")
            vals.append(v)
        for combo in itertools.product(*vals):
            lp = dict(SEAT_PRESET["circle"], form=form, **dict(zip(keys, combo)), strict=True)
            for kind, place in itertools.product(ACCESS_VALUES["kind"], ACCESS_VALUES["place"]):
                plan = {"seating_layout": {"label": "p", "base": "Circle Around a Table", "override": lp},
                        "accessory_theme": {"label": "a", "base": "Magazine Racks",
                                            "override": {"kind": kind, "n": "2", "place": place}}}
                out.append((plan, {"form": form, "seat": lp["seat"], "form/seat": f"{form}/{lp['seat']}",
                                   "access": kind}))
    return out


BUILDERS3[ROOM] = waiting_room
