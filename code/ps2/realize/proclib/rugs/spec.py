from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from ..core.mesh import MeshBuilder, earcut
from ..core.params import spec
from ..core.rng import rng
from ..window import _dgeo as G

GV = 2
CAT = "rugs"


@dataclass(frozen=True)
class Params:
    kind: Literal["big", "kids", "bath", "felt"] = "big"
    pattern: Literal["solid", "border", "geometric", "kilim", "medallion", "stripe"] = "border"
    pile: Literal["flat", "low", "shag"] = "low"
    shape: Literal["rect", "round"] = "rect"
    fringe: Literal["none", "fringe"] = "none"


PARAMS = {

    "kind": spec(("big", "large rug with a pattern"), ("kids", "children's play rug"), ("bath", "woven bath mat"),
                 ("felt", "plain felt rug"),
                 note="fixed by the slot (flooring / decor values own the rug); never asked"),
    "pattern": spec(("solid", "plain rug"), ("border", "plain with a contrast border"),
                    ("geometric", "geometric pattern"), ("kilim", "flat-woven tribal pattern"),
                    ("medallion", "ornate medallion pattern"), ("stripe", "striped rug"), default="border"),
    "pile": spec(("flat", "flat weave"), ("low", "low pile"), ("shag", "thick shaggy pile"), ordered=True,
                 axis="thin -> thick", default="low", affects_dims=True,
                 note="flat is 6 mm thick; low and shag fill the envelope height (12-13 mm); shag adds a lumpy top"),
    "shape": spec(("rect", "rectangular"), ("round", "round or oval"),
                  note="2 values: round is an ellipse filling the envelope (a circle in a square envelope)"),
    "fringe": spec(("none", "no fringe"), ("fringe", "fringed ends"),
                   note="2 values: a binary feature with no middle value"),
}

BASE_KIND = {"big_rug": "big", "rug": "kids", "bath_mat": "bath", "zone_rug": "felt", "stage_rug": "felt"}
DEFAULT = {"big": "medallion", "kids": "border", "bath": "solid", "felt": "border"}
EXEMPT = ()
JOINTS = ()


def kind_of(slot):
    return BASE_KIND.get(getattr(slot, "base", None), "felt") if slot is not None else "big"


def default_for(slot):
    k = kind_of(slot)
    return {"kind": k, "pattern": DEFAULT[k], "pile": "flat" if k == "bath" else "low"}


def constrain(room, plan, slot=None):
    from . import legacy as _L
    return _L.constrain(room, plan, slot)


THICK_FLAT = 0.006


def dims(params, envelope):
    w, d, h = envelope
    return (w, d, min(h, THICK_FLAT)) if params.pile == "flat" else (w, d, h)


DEF_COLS = {"big": [[0.12, 0.18, 0.29], [0.85, 0.72, 0.49], [0.54, 0.17, 0.17], [0.91, 0.86, 0.75]],
            "kids": [[0.24, 0.35, 0.5], [0.85, 0.78, 0.65]],
            "bath": [[0.55, 0.45, 0.3], [0.75, 0.66, 0.5]],
            "felt": [[0.45, 0.4, 0.36], [0.75, 0.7, 0.64]]}
PILE_ACG = {"flat": "acg:Fabric022", "low": "acg:Carpet002", "shag": "acg:Carpet012"}
PILE_ROUGH = {"flat": 0.72, "low": 0.9, "shag": 0.97}
PILE_CONTRAST = {"flat": 1.35, "low": 1.0, "shag": 0.55}
PILE_LIFT = {"flat": 0.0, "low": 0.0, "shag": 0.04}


def pile_cols(cols, pile, contrast=True):
    f, lift = (PILE_CONTRAST[pile] if contrast else 1.0), PILE_LIFT[pile]
    if f == 1.0 and not lift:
        return [list(c) for c in cols]
    m = [sum(c[i] for c in cols) / len(cols) for i in range(3)]
    out = []
    for c in cols:
        q = [m[i] + f * (c[i] - m[i]) for i in range(3)]
        out.append([round(min(1.0, max(0.0, v + lift * (1.0 - v))), 4) for v in q])
    return out


def _lum(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def palette(slot, kind):
    cols = G.kit_colours(slot) if slot is not None else []
    cols = cols or DEF_COLS[kind]
    if len(cols) == 1:
        cols = [G.shade(cols[0], 0.6), cols[0]]
    dark = min(cols, key=_lum)
    light = max(cols, key=_lum)
    acc = [c for c in cols if c is not dark and c is not light] or [G.shade(dark, 1.8)]
    return dark, light, acc


def _solid(c, pile, tile=0.6):
    return {"acg": PILE_ACG[pile], "tile": [tile, tile], "mul": list(c), "rough": PILE_ROUGH[pile]}


def _pat(kind, cols, tile, n, pile):
    return {"pat": {"kind": kind, "cols": [list(c) for c in cols], "tile": list(tile), "n": n},
            "tile": list(tile), "rough": PILE_ROUGH[pile]}


def materials(params, P, M, slot=None):
    k, pt, pile = params.kind, params.pattern, params.pile
    dark, light, acc = palette(slot, k)
    if k != "bath":
        q = pile_cols([dark, light] + list(acc), pile, contrast=pt != "solid")
        dark, light, acc = q[0], q[1], q[2:]
    if k == "bath":
        base = G.kit_mat(slot, "m", default={"acg": "acg:Wicker010A", "tile": [0.35, 0.35], "rough": 0.8})
        band = dict(base, mul=G.shade(G.kit_colour(base) or [0.75, 0.66, 0.5], 0.55))
        return {"pattern": base, "fabric": band, "piping": {"rgb": [0.86, 0.8, 0.68], "rough": 0.9}}
    out = {"piping": {"rgb": G.shade(light, 1.15), "rough": 0.9}}
    if pt == "solid":
        out["pattern"] = _solid(light if k != "kids" else light, pile)
    elif pt == "border":
        out["pattern"], out["fabric"] = _solid(light, pile), _solid(dark, pile)
    elif pt == "geometric":
        out["pattern"] = _pat("checker", [light, dark], (0.6, 0.6), 4, pile)
        out["fabric"] = _solid(dark, pile)
    elif pt == "kilim":
        out["pattern"] = _pat("diamond", [acc[0], dark, light, acc[-1]], (0.5, 0.5), 2, pile)
        out["fabric"] = _pat("stripes", [dark, acc[0]], (0.12, 0.12), 3, pile)
    elif pt == "medallion":
        out["pattern"] = _pat("encaustic", ([acc[-1], acc[0], dark, light] if len(acc) > 1 else
                                            [acc[0], light, dark, light]), (1.1, 1.1), 2, pile)
        out["fabric"] = _pat("diamond", [dark, acc[0], acc[-1]], (0.24, 0.24), 1, pile)
    else:
        out["pattern"] = _pat("stripes", [light, dark], (0.8, 0.8), 4, pile)
    return out


N_OUT = 128
FRINGE_L = 0.10
FRINGE_PITCH, FRINGE_W, FRINGE_T, FRINGE_HEAD = 0.012, 0.006, 0.003, 0.015
FRINGE_MAX_END, FRINGE_MAX_ROUND = 320, 640
BORDER = {"big": 0.32, "kids": 0.15, "bath": 0.06, "felt": 0.08}


def outline(shape, a, b, t, n=N_OUT, rc=0.015):
    aa, bb = max(a - t, 1e-4), max(b - t, 1e-4)
    th = np.linspace(0, 2 * math.pi, n, endpoint=False)
    if shape == "round":
        return np.c_[aa * np.cos(th), bb * np.sin(th)]
    r = max(min(rc - t, aa, bb), 0.0)

    c, s = np.cos(th), np.sin(th)
    with np.errstate(divide="ignore"):
        tx = np.where(np.abs(c) > 1e-12, aa / np.abs(c), np.inf)
        ty = np.where(np.abs(s) > 1e-12, bb / np.abs(s), np.inf)
    rr = np.minimum(tx, ty)
    P = np.c_[rr * c, rr * s]
    if r > 0:
        cx, cy = aa - r, bb - r
        for i in range(n):
            x, y = P[i]
            if abs(x) > cx and abs(y) > cy:
                ox, oy = math.copysign(cx, x), math.copysign(cy, y)
                v = np.array([x - ox, y - oy])
                P[i] = [ox, oy] + v / max(np.linalg.norm(v), 1e-12) * r
    return P


def _body(mb, p, a, b, h, w0, d0, cx_off):
    pile, shape = p.pile, p.shape
    bw = 0.0 if p.pattern in ("solid", "stripe") else min(BORDER[p.kind], 0.3 * min(a, b))
    edge = {"flat": 0.0, "low": 0.004, "shag": 0.012}[pile]
    drop = {"flat": 0.0, "low": 0.003, "shag": 0.005}[pile]
    m = min(a, b)
    ts = [0.0] + ([edge] if edge else [])
    if bw:
        ts.append(bw)
    nfield = 30 if pile == "shag" else 3
    lo = (bw or edge or 0.0)
    ts += list(np.linspace(lo, m, nfield + 1)[1:])
    ts = sorted(set(round(t, 6) for t in ts))
    ts[-1] = m - 1e-4
    jit = rng(CAT, 0).random((len(ts), N_OUT))
    rings = []
    for i, t in enumerate(ts):
        z = h - (drop if t == 0.0 else 0.0)
        ring = outline(shape, a, b, t)
        zz = np.full(N_OUT, z)
        if pile == "shag" and t >= edge and i < len(ts) - 1:
            zz = h - 0.008 * jit[i]
        rings.append(np.c_[ring[:, 0] + cx_off, ring[:, 1], zz])
    side_top = rings[0]
    base = np.c_[side_top[:, 0], side_top[:, 1], np.zeros(N_OUT)]

    mb.loft([base, side_top], "fabric" if bw else "pattern", closed=True, caps=False, smooth=False,
            part="body")

    tri = earcut(base[:, :2] - [cx_off, 0])
    mb.emit(base, [t[::-1] for t in tri], "fabric" if bw else "pattern", part="body")

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        role = "fabric" if (bw and ts[i + 1] <= bw + 1e-9) else "pattern"
        V = np.vstack([r0, r1])
        faces = [[j, (j + 1) % N_OUT, N_OUT + (j + 1) % N_OUT, N_OUT + j] for j in range(N_OUT)]
        uv = np.array([[V[q, 0] + w0 / 2, V[q, 1] + d0 / 2] for f in faces for q in f])
        mb.emit(V, faces, role, smooth=(pile == "shag"), uv=uv, part="body")


def _fringe(mb, p, a, b, w, d):
    pitch, sw, st, hb = FRINGE_PITCH, FRINGE_W, FRINGE_T, FRINGE_HEAD
    with mb.in_part("fringe"):
        if p.shape == "rect":
            pitch = max(pitch, (2 * b - 0.06) / FRINGE_MAX_END)
            ys = np.arange(-b + 0.03, b - 0.03 + 1e-9, pitch)
            for s in (-1, 1):
                x0, x1 = sorted((s * a, s * (a + hb)))
                mb.box([x0, -b + 0.02, 0.0], [x1, b - 0.02, 0.004], "piping")
                for y in ys:
                    x0, x1 = sorted((s * (a + hb), s * w / 2))
                    mb.box([x0, y - sw / 2, 0.0], [x1, y + sw / 2, st], "piping")
        else:
            n = min(FRINGE_MAX_ROUND, max(24, int(2 * math.pi * math.sqrt((a * a + b * b) / 2) / pitch)))
            for k in range(n):
                th = 2 * math.pi * k / n
                c, s_ = math.cos(th), math.sin(th)
                p0 = np.array([a * c, b * s_])
                p1 = np.array([w / 2 * c, d / 2 * s_])
                L = float(np.linalg.norm(p1 - p0))
                ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
                ca, sa = math.cos(ang), math.sin(ang)
                cs = np.array([[0, -sw / 2], [L, -sw / 2], [L, sw / 2], [0, sw / 2]])
                pts = p0 + cs @ np.array([[ca, sa], [-sa, ca]])
                mb.prism(pts, 0.0, st, "piping")


def mesh(params, dims, seed):
    w, d, h = (float(v) for v in dims)
    mb = MeshBuilder()
    fr = params.fringe == "fringe"
    if params.shape == "rect":
        a = w / 2 - (FRINGE_L if (fr and w >= d) else 0.0)
        b = d / 2 - (FRINGE_L if (fr and d > w) else 0.0)
    else:
        a, b = w / 2 - (FRINGE_L if fr else 0.0), d / 2 - (FRINGE_L if fr else 0.0)
    if params.shape == "rect" and fr and d > w:
        _body_rot(mb, params, a, b, w, d, h)
    else:
        _body(mb, params, a, b, h, w, d, 0.0)
        if fr:
            _fringe(mb, params, a, b, w, d)
    return mb.build()


def _body_rot(mb, params, a, b, w, d, h):
    from ..core.mesh import Rz
    with mb.at(Rz(math.pi / 2)):
        _body(mb, params, b, a, h, d, w, 0.0)
        _fringe(mb, params, b, a, d, w)
