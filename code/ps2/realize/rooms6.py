from __future__ import annotations

import math

from . import build as B
from . import core
from . import rooms as RM
from .rooms import (OPS, fill_chair, fill_plant, fill_wall, hints, on_top, put_asset, skin_wall, tile_of, wall_asset,
                    window_treatment)

PI = math.pi
WALL_YAW = {0: PI, 1: -PI / 2, 2: 0.0, 3: PI / 2}


def jv(P, attr):
    from .realize import jev
    return jev()["values"].get(P.room, {}).get(attr, {}).get(P.v[attr], {})


def kp(P, kind):
    return P.kind[kind][2]


def top1(d, default=None):
    return next(iter(d), default) if d else default


COUNTER_V6 = {
    "Engineered Quartz": {"acg": "acg:Granite002A", "tile": [0.35, 0.35], "tint": [0.0, 0.25, 1.3], "rough": 0.12},
    "Butcher Block Wood": {"acg": "acg:WoodFloor040", "tile": [0.5, 0.5], "rough": 0.45},
    "Natural Marble": {"tile": [1.1, 1.1], "rough": 0.08},
    "Classic Granite": {"tile": [0.8, 0.8], "rough": 0.15},
    "Polished Concrete": {"rough": 0.22}}


def surf(P, kind, default):
    return top1(jv(P, P.kind[kind][0]).get("surface"), default)


def style(P):
    return max(P.styles, key=P.styles.get) if P.styles else "none"


def add_top(R, o, w, d, z, hmax=0.6, dx=0.0, dy=0.0):
    if o is None:
        return None
    ox, oy = B.rot(dx, dy, o["yaw"])
    t = {"id": o["id"], "x": round(o["x"] + ox, 4), "y": round(o["y"] + oy, 4), "yaw": o["yaw"], "w": w, "d": d,
         "z": z, "hmax": hmax}
    R.tops.append(t)
    return t


def pw(R, parts, base, typ, wall, s, z=0.0, gap=0.01, **kw):
    return R.put(R.proc_wall(parts, base, typ, wall, s, z=z, gap=gap, **kw))


def pt(R, wall, s, off):
    x, y, _ = R.wall_xy(wall, s, 0.0, off)
    return x, y


def first_put(R, objs):
    for o in objs:
        if o is not None and not R.conflict(o):
            return R.put(o)
    if objs and objs[0] is not None:
        R.dropped.append(f"{objs[0]['id']}:no_valid_position")
    return None


def hang(R, wall, s, z, w, h, frame, i, kind=None, base="art"):
    P = R.P
    p = B.painting(R.M, w, h, frame, RM.art_cols(P, i), P.seed * 100 + i, kind or RM.art_kind(P, i))
    o = R.put(R.proc_wall(p, base, "painting", wall, s, z=z, gap=0.02, placement="wall_mounted"))
    if o is not None:
        R.hung.append((wall, s, z, w, h))
    return o


def chairs_around(R, a, cx, cy, n, r, base="chair", a0=0.0, role=None):
    out = []
    for k in range(n):
        ang = a0 + 2 * PI * k / n
        x, y = cx + r * math.cos(ang), cy + r * math.sin(ang)
        out.append(put_asset(R, a["type"] if a else "chair", base, x, y, B.yaw_to(x, y, cx, cy), a=a, role=role))
    return [o for o in out if o is not None]


def table_set(R, x, y, yaw, tw, td, n, chair, table_obj=None, gap=0.05, ends=False):
    t = R.put(table_obj) if table_obj is not None else None
    if chair is None:
        return t, []
    cd = chair["size_d_m"]
    per = max(1, n // 2) if not ends else max(1, (n - 2) // 2)
    pts = []
    for side in (-1, 1):
        for k in range(per):
            dx = (k - (per - 1) / 2) * min(0.62, tw / per)
            dy = side * (td / 2 + cd / 2 + gap)
            pts.append((dx, dy, 0.0 if side > 0 else PI))
    if ends:
        for side in (-1, 1):
            pts.append((side * (tw / 2 + cd / 2 + gap), 0.0, -side * PI / 2))
    out = []
    for (dx, dy, ry) in pts[:n]:
        ox, oy = B.rot(dx, dy, yaw)
        out.append(put_asset(R, chair["type"], "chair", x + ox, y + oy, yaw + ry, a=chair))
    return t, [o for o in out if o is not None]


def front_mat(P, M, light_pref=False):
    st = style(P)
    if st in ("modern_minimalist", "contemporary", "scandinavian", "japandi") or light_pref:
        return M.paint(B.hexmix(P.wall_hex, "#ffffff", 0.55), 0.45)
    if st in ("industrial",):
        return M.paint(B.hexmix(P.acc[0], "#202020", 0.55), 0.5)
    return M.wood()


def drawer_tower(M, w, h, d, front, n=6):
    p = core.Parts()
    p.mat("f", **front)
    p.mat("h", **M.metal())
    p.mat("k", **M.paint("#202020", 0.8))
    p.box([0, 0, 0.04], [w - 0.02, d - 0.04, 0.08], "k")
    dh = (h - 0.08) / n
    for i in range(n):
        z = 0.08 + dh * (i + 0.5)
        p.box([0, 0, z], [w, d, dh - 0.008], "f")
        p.box([0, -d / 2 - 0.01, z + dh * 0.22], [w * 0.5, 0.016, 0.014], "h")
    return p


def towel_shelf(M, P, w, h, d, n=4):
    p = core.Parts()
    p.mat("w", **M.wood())
    for i, c in enumerate(P.acc):
        p.mat(f"t{i}", **M.fabric(B.hexmix(c, "#ffffff", 0.4), "cotton", 0.3))
    p.mat("b", **M.acg("acg:Wicker005", 0.4))
    p.mat("c", **M.ceramic(B.hexmix(P.acc[0], "#ffffff", 0.6)))
    for sx in (-w / 2 + 0.015, w / 2 - 0.015):
        p.box([sx, 0, h / 2], [0.03, d, h], "w")
    for j in range(n):
        z = 0.08 + j * (h - 0.12) / (n - 1)
        p.box([0, 0, z], [w, d, 0.025], "w")
        if j == 0:
            p.box([0, 0, z + 0.13], [w - 0.08, d - 0.06, 0.24], "b")
        elif j < n - 1:
            for k in range(3):
                p.cyl([0, -d / 2 + 0.07 + k * 0.1, z + 0.055], 0.045, w - 0.08, f"t{(j + k) % len(P.acc)}", ax="x", n=14)
        else:
            for k in range(2):
                p.cyl([-w / 4 + k * w / 2, 0, z + 0.07], 0.045, 0.12, "c", r2=0.035, n=14)
    return p


def rail_wires(M, L, z_rail, drops):
    p = core.Parts()
    p.mat("m", **M.metal("black"))
    p.box([0, 0, z_rail], [L, 0.03, 0.03], "m")
    for (x, zt, w) in drops:
        for sx in (-w * 0.35, w * 0.35):
            p.box([x + sx, 0, (zt + z_rail) / 2], [0.004, 0.004, z_rail - zt], "m")
    return p


def waiting_kit(P, M):
    mf = P.v.get("material_focus")
    wood = M.acg(P.wood_mat("mid"), 1.0, rough=0.2)
    return {
        "polished_wood_glass": dict(front=wood, top=M.glass(), legs=wood, ttop=M.glass(), seat={"wood": 2.0}),
        "exposed_concrete_metal": dict(front=M.acg("acg:Concrete034", 1.5), top=M.metal("black"), legs=M.metal("black"),
                                       ttop=M.acg("acg:Concrete031", 1.0), seat={"metal": 2.5, "leather": 1.5}),
        "soft_textiles_carpet": dict(front=M.fabric(P.acc[1], "felt", 0.5), top=M.wood(), legs=M.wood(),
                                     ttop=M.fabric(P.acc[2], "felt", 0.4), seat={"fabric": 2.0}, rug=True, soft=True),
        "natural_stone_timber": dict(front=M.acg("acg:Planks021", 1.2), top=M.acg("acg:Travertine009", 1.0),
                                     legs=M.acg("acg:Planks021", 1.0), ttop=M.acg("acg:Marble012", 1.0),
                                     seat={"wood": 2.0}, block=True),
        "high_gloss_laminate": dict(front=M.gloss(B.hexmix(P.acc[0], "#ffffff", 0.3)), top=M.gloss("#f4f4f2"),
                                    legs=M.gloss("#f4f4f2"), ttop=M.gloss(B.hexmix(P.acc[1], "#ffffff", 0.2)),
                                    seat={"plastic": 2.5}),
        "woven_rattan_fabric": dict(front=M.acg("acg:Wicker004", 0.5), top=M.wood(), legs=M.acg("acg:Wicker004", 0.4),
                                    ttop=M.wood(), seat={"wicker": 3.5, "fabric": 0.5}, drum=True),
    }.get(mf)


def kit_table(M, kit, w, d, h, round_=False):
    p = core.Parts()
    p.mat("t", **kit["ttop"])
    p.mat("l", **kit["legs"])
    if kit.get("soft"):
        p.rbox([0, 0, h / 2], [w, d, h], "t", r=0.06, seg=4)
        return p
    if kit.get("block") or kit.get("drum"):
        if round_:
            p.cyl([0, 0, (h - 0.04) / 2], min(w, d) * 0.36, h - 0.04, "l", n=32)
            p.cyl([0, 0, h - 0.02], w / 2, 0.04, "t", n=32)
        else:
            p.box([0, 0, (h - 0.04) / 2], [w * 0.7, d * 0.6, h - 0.04], "l")
            p.box([0, 0, h - 0.025], [w, d, 0.05], "t")
        return p
    return B.table_proc(M, w, d, h, top=kit["ttop"], legs=kit["legs"], round_=round_)


def counter_desk(M, P, w, d, h, front, top=None):
    p = core.Parts()
    p.mat("f", **front)
    p.mat("t", **(top or M.acg(P.wood_mat(), 1.0)))
    p.box([0, -d / 2 + 0.03, h / 2], [w, 0.06, h], "f")
    for sx in (-w / 2 + 0.03, w / 2 - 0.03):
        p.box([sx, 0, h / 2], [0.06, d, h], "f")
    p.box([0, -0.05, h + 0.02], [w + 0.04, d * 0.45, 0.04], "t")
    p.box([0, 0.12, 0.74], [w - 0.1, d - 0.26, 0.035], "t")
    return p


OPS[("bathroom", "vanity_layout")] = {
    "Floating Double Sink": "procedural wall-hung 1.5 m vanity, two basins, drawer fronts, 0.32 m above the floor, on the left wall",
    "Freestanding Single Basin": "procedural 0.8 m washstand on four legs with a vessel basin on top",
    "Corner Compact Unit": "procedural compact 0.55 m vanity in the corner between the left wall and the shower",
    "Wall-Mounted Console": "procedural 1.0 m console: stone slab on two metal legs, towel bar, open below",
    "Custom Built-In Cabinet": "procedural 1.25 m vanity cabinet joined to a full-height built-in tall cabinet",
    "Pedestal Sink": "procedural ceramic pedestal basin"}
OPS[("bathroom", "shower_configuration")] = {
    "Frameless Glass Walk-in": "procedural walk-in shower in the back-left corner: tiled tray, one frameless glass panel, rain head",
    "Black-Framed Glass Enclosure": "procedural shower with two glass sides in black metal frames",
    "Tub-Shower Combo with Curtain": "procedural 1.65 m bathtub with a pleated curtain on a rod and a shower head",
    "Open Concept with Bench": "procedural open tiled shower area with a built-in tiled bench, no glass"}
OPS[("bathroom", "storage_solution")] = {
    "Hidden Cabinet Drawers": "procedural tall six-drawer tower right of the window",
    "Open Shelving Units": "procedural open shelf tower with rolled towels, a basket and jars, right of the window",
    "Recessed Wall Niches": "procedural thickened wall section with two niches holding bottles, behind the toilet",
    "Over-Toilet Cabinet": "procedural wall cabinet above the toilet",
    "Integrated Vanity Drawers Only": "no storage furniture besides the vanity drawers"}
OPS[("bathroom", "mirror_type")] = {
    "Oversized Full Wall": "frameless mirror as wide as the vanity (at least 1.0 m), from 1.15 m up to 2.45 m",
    "Antique Ornate Frame": "0.75 x 0.95 m mirror in a gold frame with crest ornaments",
    "Tri-Fold Medicine Cabinet": "0.8 x 0.7 m mirrored three-door cabinet, 0.14 m deep",
    "Asymmetrical Cluster": "three frameless mirrors of different sizes at different heights"}


def bathroom(R):
    hints(R)
    P, M = R.P, R.M
    W, D, H = R.W, R.D, R.H
    R.window_force = "roman"
    window_treatment(R)
    R.hung = []
    wmid = P.walls.get("material")
    wmat = M.acg(wmid, tile_of(wmid, 0.6), tint=P.surf_tint(core.catalog()["mat_by_id"].get(wmid, {}).get("mean_srgb")
                                                           or [0.5, 0.5, 0.5])) if wmid else M.paint(P.wall_hex, 0.5)
    front = front_mat(P, M)

    shk = kp(P, "shower")["kind"]
    sp = B.shower(M, P, shk, w=1.15, d=0.95, tile=wmat if wmid else None)
    lo, hi = sp.bbox()
    sw, sd = hi[0] - lo[0], hi[1] - lo[1]
    typ = "bathtub" if shk == "tub" else "shower"
    R.put(R.proc(sp, typ, typ, sw / 2 + 0.005, D - sd / 2 - 0.005, 0.0))
    y_sh, x_sh = D - sd - 0.01, sw + 0.01

    vk = kp(P, "vanity")
    vkind = vk["kind"]
    vw = 1.25 if vkind == "builtin" else vk["w"]
    vp = B.vanity(M, P, vkind, vw, vk["basins"], front, None, P.seed)
    vlo, vhi = vp.bbox()
    if vkind == "corner":
        vy = y_sh - vw / 2 - 0.03
    elif vkind == "builtin":
        tp = B.tall_unit(M, 0.45, 2.1, 0.5, front)
        pw(R, tp, "tall_cabinet", "cabinet", 3, D - 0.31, gap=0.005)
        vy = 0.56 + vw / 2
    else:
        vy = min(1.0 if vk["basins"] == 2 else 1.15, y_sh - vw / 2 - 0.25)
    vs = D - vy
    van = pw(R, vp, "vanity", "vanity", 3, vs, z=vlo[2] if vlo[2] > 0.01 else 0.0, gap=0.005)
    zc = 0.86 + (0.14 if vkind == "washstand" else 0.0)
    if van is not None:
        bas = [0.0] if vk["basins"] == 1 else [-vw / 4, vw / 4]
        free = [(-vw / 2 + 0.05, b - 0.23) for b in bas[:1]] + [(b + 0.23, vw / 2 - 0.05) for b in bas[-1:]]
        if len(bas) == 2:
            free.append((bas[0] + 0.23, bas[1] - 0.23))
        for (a, b) in free:
            if b - a >= 0.12 and vkind not in ("pedestal",):
                add_top(R, van, b - a, 0.28, zc, 0.35, dx=(a + b) / 2, dy=0.05)
    zm = zc + 0.29
    mk = kp(P, "mirror")["kind"]
    room_s0, room_s1 = D - y_sh + 0.04, D - 0.05
    if mk == "full":
        mw = max(vw, 1.0)
        mh = 2.45 - zm
    elif mk == "ornate":
        mw, mh = 0.75, 0.95
    elif mk == "trifold":
        mw, mh = 0.8, 0.7
    else:
        mw, mh = 0.9, 0.8
    ms = min(max(vs, room_s0 + mw / 2 + 0.02), room_s1 - mw / 2)
    if mk == "cluster":
        for i, (ds, dz, w, h) in enumerate(((-0.24, 0.12, 0.42, 0.58), (0.22, 0.4, 0.3, 0.3), (0.26, -0.02, 0.34, 0.27))):
            pw(R, B.mirror(M, P, "full", w, h), "mirror", "mirror", 3, ms + ds, z=zm + dz, gap=0.006,
               placement="wall_mounted")
    else:
        pw(R, B.mirror(M, P, mk, mw, mh), "mirror", "mirror", 3, ms, z=zm, gap=0.006, placement="wall_mounted")
    zs = zm + min(mh, 0.9) * 0.5
    R.mirror_sconce_spots = [(3, ms - mw / 2 - 0.2, zs), (3, ms + mw / 2 + 0.2, zs)]

    sto = kp(P, "bath_storage")["kind"]
    xt = max(x_sh + 0.33, 1.95)
    gap_t = 0.02
    if sto == "niches":
        nwall = B.niche_wall(M, 0.6, H - 0.01, 0.16, wmat, [P.acc[0], P.acc[1], "#f2efe8"], P.seed)
        if pw(R, nwall, "niche_wall", "wall_niche", 2, W - xt, gap=0.002) is not None:
            gap_t = 0.18
    ta = R.pick("toilet", None, w=(0.34, 0.52), d=(0.48, 0.8), h=(0.68, 1.0))
    toilet = wall_asset(R, "toilet", "toilet", 2, W - xt, gap=gap_t, a=ta)
    th = toilet["size"][2] if toilet else 0.8
    if sto == "tall_cabinet":
        o = pw(R, drawer_tower(M, 0.36, 1.9, 0.42, front, 6), "drawers", "cabinet", 2, 0.2, gap=0.005)
        add_top(R, o, 0.28, 0.32, 1.9, 0.4)
    elif sto == "open_shelves":
        o = pw(R, towel_shelf(M, P, 0.36, 1.75, 0.36), "shelves", "shelf", 2, 0.2, gap=0.005)
        add_top(R, o, 0.28, 0.3, 1.75, 0.35)
    elif sto == "over_toilet":
        p = B.wall_cabinets(M, 0.6, "closed", front, depth=0.24, h=0.62, acc=P.acc, seed=P.seed)
        o = pw(R, p, "wall_cabinet", "cabinet", 2, W - xt, z=max(1.25, th + 0.35), gap=0.005, placement="wall_mounted")
        add_top(R, o, 0.5, 0.2, max(1.25, th + 0.35) + 0.62, 0.3)

    wall_asset(R, "towel_rack", "towel_rack", 1, 2.1, gap=0.01, z=1.05, w=(0.4, 0.8), h=(0.1, 0.9), placement="wall_mounted")
    wall_asset(R, "laundry_hamper", "hamper", 1, 2.72, gap=0.03, w=(0.3, 0.5), h=(0.4, 0.75), role="textile2")
    wall_asset(R, "trash_can", "bin", 2, W - (xt + 0.45), gap=0.04, w=(0.25, 0.45), h=(0.4, 0.7))

    R.focus = [(1.75, 1.45)]
    R.rug = (max(1.0, x_sh - 0.45), y_sh - 0.33, 0.9, 0.55)
    R.plant_spots = [(W - 0.27, 1.38), (x_sh + 0.17, D - 0.22), (2.0, 1.2)]
    over = sto in ("over_toilet",)
    R.art_spans = [(2, W - xt - 0.34, W - xt + 0.34, (th + 0.05) if not over else 2.2)] if not over else []
    R.art_spans.append((1, 0.25, 1.15, 0.95))
    R.art_cols = 2
    R.lamp_spots = []
    R.sconce_spots = [(3, ms - mw / 2 - 0.2, zs), (3, ms + mw / 2 + 0.2, zs)]


OPS[("kitchen", "cabinet_finish")] = {
    "Glossy Solid Color": "flat doors in a high-gloss palette colour (roughness 0.1), closed uppers",
    "Matte Wood Grain": "flat doors in the JEV-chosen wood texture, closed uppers",
    "Open Shelving Only": "painted base doors; open wooden shelves with dishes instead of upper cabinets",
    "Shaker Painted": "framed (shaker) doors in a light palette paint, closed uppers",
    "Glass Front": "shaker base doors; glass-front uppers showing dishes",
    "Two-Tone Combination": "dark palette base doors with white uppers"}
OPS[("kitchen", "spatial_layout")] = {
    "Island Centered": "back-wall run (fridge, hob, sink under the window) + 2.0 x 0.9 m island in the middle",
    "L-Shape Corner": "runs on the back and left walls meeting in the back-left corner; fridge at the back-right",
    "Peninsula Divider": "back-wall run + 2.0 m peninsula run perpendicular to it on the right; pantry tower",
    "U-Shape Wrap": "runs on the left, back and right walls; fridge at the front of the right run",
    "Galley Corridor": "two parallel runs on the left and right walls; the back wall stays free",
    "Straight Single-Wall": "one run on the back wall: fridge, hob with hood, sink under the window"}
OPS[("kitchen", "countertop_material")] = {
    "Engineered Quartz": "countertop texture = JEV choice (Marble/Terrazzo/Granite)",
    "Butcher Block Wood": "countertop texture = JEV choice (Wood)",
    "Polished Concrete": "countertop texture = JEV choice (Concrete)",
    "Natural Marble": "countertop texture = JEV choice (Marble)",
    "Classic Granite": "countertop texture = JEV choice (Granite)",
    "Stainless Steel": "countertop = brushed steel metal shader"}
OPS[("kitchen", "backsplash_type")] = {
    "Full Slab Extension": "backsplash skin in the countertop material from the counter to the uppers",
    "Exposed Brick": "backsplash skin = JEV choice (Bricks)",
    "Textured Stone": "backsplash skin = JEV choice (Travertine/Granite/Bricks)",
    "Classic Subway": "backsplash skin = JEV choice (Tiles)",
    "Geometric Mosaic": "backsplash skin with a procedural mosaic pattern in the palette colours",
    "Large Format Porcelain": "backsplash skin = JEV choice (Porcelain/Tiles)"}
OPS[("kitchen", "dining_seating")] = {
    "Bar Stools at Counter": "three stools (JEV) at the island or peninsula; otherwise a bar table with stools",
    "Small Dining Table": "small dining table (JEV) with two to four chairs (JEV)",
    "Built-in Banquette": "procedural L-shaped upholstered banquette in the front-left corner with a table",
    "No Seating": "no seating"}


def kitchen(R):
    hints(R)
    P, M = R.P, R.M
    W, D, H = R.W, R.D, R.H
    lay = kp(P, "layout")["p"]
    cab = kp(P, "cabinet")
    din = kp(P, "dining")["kind"]
    st = style(P)
    R.window_force = "none" if P.light.get("sheer") else ("blinds" if st == "industrial" else "roman")
    window_treatment(R)
    R.hung = []
    fin = cab["finish"]
    if fin == "gloss":
        fb = fu = M.gloss(B.hsvadj(P.acc[0], 0.9, 0.95))
    elif fin == "wood":
        fb = fu = M.wood()
    elif fin == "twotone":
        fb, fu = M.paint(B.hexmix(P.acc[0], "#1e2326", 0.4), 0.5), M.paint("#f1f0ec", 0.5)
    else:
        fb = fu = M.paint(B.hexmix(P.acc[1], "#ffffff", P.lift(0.35)), 0.5)
    cprm = kp(P, "counter")
    if cprm.get("steel"):
        ctop = M.metal("steel")
    else:
        cm = surf(P, "counter", "acg:Marble012")
        ctop = M.acg(cm, tile_of(cm, 1.2))


        ov = COUNTER_V6.get(P.v.get("countertop_material"))
        ctop = dict(ctop, **ov) if ov else ctop
        ctop["res"] = 1024
    bprm = kp(P, "backsplash")
    if bprm.get("same"):
        bs = ctop
    elif bprm.get("pat"):
        cols = [B.rgb(P.acc[0]), B.rgb(P.acc[1]), B.rgb(B.hexmix(P.acc[2], "#ffffff", 0.5)), B.rgb("#f2f2f0")]
        bs = {"pat": {"kind": "mosaic", "cols": cols, "tile": [0.3, 0.3], "n": 8}, "rough": 0.25}
    else:
        bm = surf(P, "backsplash", "acg:Tiles107")
        bs = M.acg(bm, tile_of(bm, 0.6))
        bs["res"] = 1024
    door, up = cab["door"], cab["uppers"]
    steel = st in ("industrial", "modern_minimalist", "contemporary")
    sconce = "sconces" in P.fx_kinds
    ur = 1.35 if sconce else 1.62
    ul = 3.45 if sconce else 3.25
    sinkS = 2.45
    runs, ups, hood, fridge, pantry = [], [], None, None, None
    if lay in ("single", "island"):
        fridge = (2, 4.42)
        runs = [(2, 0.0, 4.03, sinkS, 3.62)]
        hood = (2, 3.62)
        ups = [(2, 0.0, ur)]
    elif lay == "peninsula":
        fridge, pantry = (2, 4.42), (2, 0.36)
        runs = [(2, 0.72, 4.03, sinkS, 3.62)]
        hood = (2, 3.62)
        ups = [(2, 0.72, ur)]
    elif lay == "L":
        fridge = (2, 0.4)
        runs = [(2, 0.79, 4.8, sinkS, None), (3, 0.62, 2.68, None, 1.65)]
        hood = (3, 1.65)
        ups = [(2, 0.79, ur), (2, ul, 4.18)]
    elif lay == "U":
        fridge = (1, 1.4)
        runs = [(3, 0.0, 2.7, None, 1.45), (2, 0.62, 4.18, sinkS, None), (1, 1.79, 4.2, None, None)]
        hood = (3, 1.45)
        ups = [(2, 0.62, ur), (2, ul, 4.18)]
    else:
        fridge = (1, 3.82)
        runs = [(3, 0.0, 2.7, 1.35, None), (1, 1.05, 3.43, None, 2.25)]
        hood = (1, 2.25)
        ups = [(3, 0.0, 0.95), (3, 1.75, 2.7)]
    fr_front = M.metal("steel") if steel else fb
    if fridge:
        pw(R, B.tall_unit(M, 0.75, 2.05, 0.65, fr_front, fridge=True), "fridge", "fridge", fridge[0], fridge[1], gap=0.01)
    if pantry:
        pw(R, B.tall_unit(M, 0.66, 2.1, 0.6, fb), "pantry", "cabinet", pantry[0], pantry[1], gap=0.01)
    run_objs = []
    for (wall, s0, s1, sk, hb) in runs:
        L, sc = s1 - s0 - 0.03, (s0 + s1) / 2
        p = B.cabinet_run(M, P, L, depth=0.6, h=0.9, door=door, front=fb, top=ctop,
                          sink_at=None if sk is None else sc - sk, hob_at=None if hb is None else sc - hb,
                          seed=P.seed + len(run_objs), faucet_h=0.18)
        o = pw(R, p, "counter", "kitchen_cabinet", wall, sc, gap=0.005)
        run_objs.append(o)
        if o is None:
            continue
        cuts = sorted(c for c in (sk, hb) if c is not None)
        cur = s0 + 0.08
        for c in cuts + [None]:
            end = (c - 0.42) if c is not None else s1 - 0.08
            if end - cur >= 0.4:
                x, y, yaw = R.wall_xy(wall, (cur + end) / 2, 0.6, 0.005)
                R.tops.append({"id": o["id"], "x": round(x, 4), "y": round(y, 4), "yaw": yaw, "w": end - cur, "d": 0.42,
                               "z": 0.9, "hmax": 0.45})
            if c is not None:
                cur = c + 0.42
        z1 = 2.1 if (up == "open" or wall == 1) else 1.45
        skin_wall(R, wall, bs, z0=0.9, z1=z1, s0=s0, s1=s1, base="backsplash")
    for (wall, s0, s1) in ups:
        if s1 - s0 < 0.45:
            continue
        p = B.wall_cabinets(M, s1 - s0 - 0.02, up, fu, depth=0.34, h=0.72, acc=P.acc, seed=P.seed)
        pw(R, p, "upper", "wall_cabinet", wall, (s0 + s1) / 2, z=1.45 if up != "open" else 1.5, gap=0.005,
           placement="wall_mounted")
    if hood:
        pw(R, B.range_hood(M, 0.6, "steel" if steel or P.metal == "chrome" else P.metal), "hood", "range_hood",
           hood[0], hood[1], z=1.6, gap=0.005, placement="wall_mounted")

    isl = None
    R.pendant_line = [(2.4, 2.1)]
    focus = (2.4, 2.1)
    if lay == "island":
        p = B.cabinet_run(M, P, 2.0, depth=0.9, h=0.9, door=door, front=fb, top=ctop, seed=P.seed + 7)
        isl = R.put(R.proc(p, "island", "kitchen_island", 2.4, 2.05, PI))
        add_top(R, isl, 1.8, 0.7, 0.9, 0.5)
        R.pendant_line = [(1.75, 2.05), (3.05, 2.05)]
        focus = (2.4, 2.05)
    elif lay == "peninsula":
        p = B.cabinet_run(M, P, 2.0, depth=0.62, h=0.9, door=door, front=fb, top=ctop, seed=P.seed + 7)
        isl = R.put(R.proc(p, "peninsula", "kitchen_island", 3.8, 2.57, -PI / 2))
        add_top(R, isl, 1.8, 0.45, 0.9, 0.5)
        R.pendant_line = [(3.8, 1.95), (3.8, 3.2)]
        focus = (3.8, 2.57)

    stool = R.pick("stool", "stool", w=(0.3, 0.6), d=(0.3, 0.6), h=(0.6, 0.86)) if din == "stools" else None
    if din == "stools":
        if lay == "island" and isl is not None:
            for x in (1.75, 2.4, 3.05):
                put_asset(R, "stool", "stool", x, 1.33, PI, a=stool)
        elif lay == "peninsula" and isl is not None:
            for y in (1.95, 2.57, 3.19):
                put_asset(R, "stool", "stool", 4.43, y, -PI / 2, a=stool)
        else:
            if lay == "galley":
                bt = R.put(R.proc_wall(B.table_proc(M, 1.25, 0.42, 1.02, top=ctop, legs=M.metal()), "bar", "bar_table", 2,
                                       2.45, gap=0.01))
                pts, yaw = [(2.05, 3.42), (2.75, 3.42)], PI
            else:
                bt = first_put(R, [R.proc(B.table_proc(M, 0.75, 0.75, 1.02, top=ctop, legs=M.metal(), round_=True),
                                          "bar", "bar_table", x, y, 0.0) for (x, y) in ((2.4, 1.85), (2.6, 2.1))])
                pts, yaw = ([(bt["x"] - 0.62, bt["y"]), (bt["x"] + 0.62, bt["y"]), (bt["x"], bt["y"] - 0.62)] if bt else []), None
            add_top(R, bt, 0.5, 0.35, 1.02, 0.4)
            if bt:
                focus = (bt["x"], bt["y"])
                R.pendant_line = [focus]
            for (x, y) in pts:
                put_asset(R, "stool", "stool", x, y, yaw if yaw is not None else B.yaw_to(x, y, bt["x"], bt["y"]), a=stool)
    elif din == "table":
        ta = R.pick("dining_table", "table", w=(0.75, 1.3), d=(0.6, 0.95), h=(0.7, 0.8))
        ch = R.pick("chair", "chair", w=(0.38, 0.6), d=(0.38, 0.65), h=(0.75, 1.05))
        cands = {"island": [(1.15, 0.95, PI / 2)], "peninsula": [(1.6, 1.4, 0.0), (1.2, 1.0, PI / 2)],
                 "single": [(2.4, 1.8, 0.0)], "L": [(2.6, 1.6, 0.0)], "U": [(2.4, 1.7, 0.0)],
                 "galley": [(2.4, 2.2, PI / 2), (2.4, 1.6, 0.0)]}[lay]
        if ta is not None:
            t = first_put(R, [R.aobj(ta, "dining_table", x, y, yaw, 0.0, 1.0, None) for (x, y, yaw) in cands])
            if t is not None:
                add_top(R, t, t["size"][0] - 0.2, t["size"][1] - 0.2, t["size"][2], 0.45)
                table_set(R, t["x"], t["y"], t["yaw"], t["size"][0], t["size"][1], 4, ch)
                focus = (t["x"], t["y"])
                R.pendant_line = [focus]
    elif din == "banquette":
        bp = B.banquette(M, P, 1.45, 1.45)
        blo, bhi = bp.bbox()
        bq = R.put(R.proc(bp, "banquette", "bench", (bhi[1] - blo[1]) / 2 + 0.01, (bhi[0] - blo[0]) / 2 + 0.01, PI / 2))
        if bq is not None:
            tp = B.table_proc(M, 0.75, 0.75, 0.74, top=M.wood(), legs=M.metal("black"), round_=True)
            t = R.put(R.proc(tp, "table", "dining_table", 0.98, 0.98, 0.0, nest=[bq["id"]]))
            add_top(R, t, 0.45, 0.45, 0.74, 0.4)
            ch = R.pick("chair", "chair", w=(0.38, 0.6), d=(0.38, 0.65), h=(0.75, 1.05))
            if ch is not None:
                put_asset(R, "chair", "chair", 1.75, 0.98, -PI / 2, a=ch)
                put_asset(R, "chair", "chair", 0.98, 1.75, 0.0, a=ch)
            focus = (0.98, 0.98)
            R.pendant_line = [focus]
            R.art_spans.append((3, D - 1.45, D - 0.25, 1.0))
    R.focus = [focus]
    R.sconce_spots = [(2, 1.62, 1.72), (2, 3.28, 1.72)]
    if lay in ("single", "island", "peninsula"):
        R.sconce_spots += [(3, 1.4, 1.75), (3, 2.6, 1.75)]
        R.art_spans += [(3, 0.6, 3.6, 0.95)]
    elif lay == "galley":
        R.art_spans += [(2, 0.25, 1.65, 0.95), (2, 3.25, 4.6, 0.95)]
    else:
        R.art_spans += [(3, 2.75 if lay == "L" else 2.8, 3.95, 0.95)]
    R.plant_spots = [(W - 0.35, 1.35), (0.35, 0.35), (W - 0.35, 0.35)]
    R.lamp_spots = []
    R.rug = (2.4, 2.2, 1.6, 0.9) if lay == "galley" else None
    R.front_fill = [fill_wall("sideboard", 1, 1.9, w=(1.0, 1.6), d=(0.3, 0.6), h=(0.7, 1.1)),
                    fill_plant(W - 0.4, 1.25), fill_wall("trash_can", 1, 2.6, top=False, w=(0.25, 0.5), h=(0.4, 0.8))]


OPS[("children_room", "furniture_layout")] = {
    "Open Floor Focus": "bed in the back-left corner, storage and activity corner on the walls, large free play area with a play rug in the middle",
    "Zoned Activity Areas": "three zones each with its own rug: sleep (bed corner), play (front right) and activity (front left)",
    "Symmetrical Centerpiece": "bed centred on the left wall between two nightstands and two matching storage units",
    "Wall-Hugging Maximized": "bed, storage, activity furniture and an extra unit end to end along the back and left walls"}
OPS[("children_room", "storage_solution")] = {
    "Open Shelves & Baskets": "procedural open bookcase with books, baskets and toys; low open shelf under the window",
    "Closed Cabinets & Built-ins": "procedural closed wardrobe (2.0 m) and a low closed cabinet under the window",
    "Modular Cubby Systems": "procedural cube shelving with fabric bins in the palette colours (tall and low units)",
    "Under-Bed Drawers": "procedural kids bed with two drawers in the base; no other storage furniture"}
OPS[("children_room", "activity_zone")] = {
    "Art & Craft Corner": "easel (JEV) + low kids table with two kids chairs and craft items",
    "Reading Nook": "low bookcase + armchair (JEV) + floor cushions + floor lamp",
    "Music Corner": "upright piano (JEV) + stool",
    "Study Desk Station": "desk (JEV) + chair + floating shelves above + desk lamp"}
OPS[("children_room", "flooring_type")] = {
    "Hardwood with Area Rugs": "floor texture = JEV choice (WoodFloor) + area rug (JEV rug design)",
    "Wall-to-Wall Carpet": "floor texture = JEV choice (Carpet)",
    "Cork Flooring": "floor texture = JEV choice (Cork)",
    "Interlocking Foam Mats": "wood floor + procedural foam-mat tiles in the palette colours over the play area"}


def children_room(R):
    hints(R)
    P, M = R.P, R.M
    W, D, H = R.W, R.D, R.H
    R.default_window = "curtain"
    R.short_curtains = True
    window_treatment(R)
    R.hung = []
    lay = kp(P, "layout")["p"]
    sto = kp(P, "kid_storage")["kind"]
    act = kp(P, "activity")["kind"]
    frame = "metal" if P.flags.get("plastic") else "wood"
    kfront = M.paint(B.hexmix(P.acc[0], "#ffffff", P.lift(0.45)), 0.5) if not P.flags.get("wicker") else M.wood()

    a = None
    if a is None:
        bp = B.bed5(M, P, 1.0, 1.95, frame, drawers=(sto == "underbed"), kids=True)
        blo, bhi = bp.bbox()
        bw, bl, bh = bhi[0] - blo[0], bhi[1] - blo[1], bhi[2] - blo[2]
        mk = lambda x, y, yaw: R.proc(bp, "bed", "bed", x, y, yaw)
    else:
        bw, bl, bh = a["size_w_m"], a["size_d_m"], a["size_h_m"]
        mk = lambda x, y, yaw: R.aobj(a, "bed", x, y, yaw, 0.0, 1.0, None)
    sym = lay == "sym"
    na = R.pick("nightstand", None, w=(0.35, 0.55), d=(0.3, 0.5), h=(0.4, 0.7))
    nw_ = na["size_w_m"] if na else 0.0
    if sym:
        bed = R.put(mk(bl / 2 + 0.03, D / 2, PI / 2))
        if na is not None:
            for sgn in (-1, 1):
                o = R.put(R.aobj(na, "nightstand", na["size_d_m"] / 2 + 0.03, D / 2 + sgn * (bw / 2 + 0.06 + nw_ / 2),
                                 PI / 2, 0.0, 1.0, None))
                if o is not None:
                    R.lamp_tops.append(add_top(R, o, o["size"][0] - 0.08, o["size"][1] - 0.08, o["size"][2], 0.6))
        R.reading_spots = [(3, D / 2 + sgn * (bw / 2 + 0.3), max(1.15, bh + 0.15)) for sgn in (-1, 1)]
        R.art_spans = [(3, D / 2 - bw / 2 + 0.05, D / 2 + bw / 2 - 0.05, bh + 0.05)]
    else:
        bed = R.put(mk(bw / 2 + 0.03, D - bl / 2 - 0.03, 0.0))
        if na is not None:
            o = R.put(R.aobj(na, "nightstand", bw + 0.09 + nw_ / 2, D - na["size_d_m"] / 2 - 0.03, 0.0, 0.0, 1.0, None))
            if o is not None:
                R.lamp_tops.append(add_top(R, o, o["size"][0] - 0.08, o["size"][1] - 0.08, o["size"][2], 0.6))
        R.reading_spots = [(3, 0.3, max(1.15, bh + 0.15))]
        R.art_spans = [(3, 0.2, bl - 0.15, bh + 0.05)]
    if bed is not None:
        add_top(R, bed, bw * 0.5, bl * 0.25, bh * 0.75 if a is None else bh * 0.6, 0.3, dy=-bl * 0.3)


    cols = [B.hexmix(c, "#ffffff", P.lift(0.2)) for c in P.acc]

    def storage(wall, s0, s1, low=False, idx=0):
        L, sc = min(s1 - s0, 1.3), (s0 + s1) / 2
        if L < 0.55:
            return None
        if sto == "open":
            h = 0.64 if low else 1.55
            p = B.bookcase(M, L, h, 0.32, 2 if low else 4, P.acc, P.seed + idx, carcass=kfront, deco=0.55, fill=0.6)
        elif sto == "closed":
            p = B.cabinet_run(M, P, L, depth=0.45, h=0.62, door="flat", front=kfront, top=M.wood("light"), seed=P.seed) if low \
                else B.wardrobe(M, min(L, 1.1), 2.0, kfront, d=0.55)
        elif sto == "cubby":
            p = B.cubbies(M, L, 0.62 if low else 1.12, cols, d=0.35, n=2 if low else 3, seed=P.seed + idx, frame=kfront)
        else:
            return None
        o = pw(R, p, "storage", "storage", wall, sc, gap=0.01)
        if o is not None and o["size"][2] < 1.8 and not low:
            add_top(R, o, o["size"][0] - 0.12, 0.24, o["size"][2], 0.5)
            R.lamp_tops.append(R.tops[-1])
        return o

    if sym:
        storage(3, 0.06, 0.95, idx=0)
        storage(3, 3.05, 3.94, idx=0)
        storage(2, 0.72, 2.08, low=True, idx=1)
        act_zone = (2, 2.42, 3.75)
    else:
        s_hi = W - (bw + 0.17 + nw_)
        main = storage(2, 2.42, s_hi, idx=0) if s_hi - 2.42 >= 0.6 else None
        if main is None:
            storage(1, 1.2, 2.5, idx=0)
        storage(2, 0.72, 2.08, low=True, idx=1)
        act_zone = (3, 2.15, 3.3 if lay == "wallhug" else 3.95)
        if lay == "wallhug":
            storage(3, 3.33, 3.97, idx=2)
            storage(1, 2.6, 3.7, idx=3)
    if sto == "underbed" and P.flags.get("tent") is None:
        put_asset(R, "toy_box", "toy_box", W - 0.4, 2.0, -PI / 2, role="decor")


    wall, s0, s1 = act_zone
    sc = (s0 + s1) / 2
    yaw_w = WALL_YAW[wall]
    if act == "art":
        wall_asset(R, "easel", "easel", wall, s0 + 0.42, gap=0.12, slot="easel", h=(1.1, 1.95), fit=(0.8, 0.8, 1.5))
        x, y = pt(R, wall, s1 - 0.5, 0.6)
        t = R.put(R.proc(B.table_proc(M, 0.75, 0.55, 0.52, top=M.paint(P.acc[1], 0.5), legs=M.wood("light")), "kids_table",
                         "table", x, y, yaw_w))
        if t is not None:
            add_top(R, t, 0.6, 0.4, 0.52, 0.3)
            kc = R.pick("kids_chair", None) or R.pick("stool", None, h=(0.3, 0.5))
            for ds in (-0.55, 0.55):
                cx, cy = pt(R, wall, s1 - 0.5 + ds, 0.6)
                if kc is not None and 0.2 < cx < W - 0.2 and 0.2 < cy < D - 0.2:
                    put_asset(R, kc["type"], "kids_chair", cx, cy, B.yaw_to(cx, cy, x, y), a=kc, role="textile2")
    elif act == "reading":
        bc = B.bookcase(M, 0.8, 0.86, 0.3, 2, P.acc, P.seed + 5, carcass=kfront, deco=0.3, fill=0.85)
        o = pw(R, bc, "low_bookcase", "bookshelf", wall, s0 + 0.45, gap=0.01)
        add_top(R, o, 0.7, 0.24, 0.86, 0.45)
        x, y = pt(R, wall, min(s1 - 0.5, s0 + 1.33), 0.66)
        put_asset(R, "armchair", "reading_chair", x, y, B.yaw_to(x, y, W / 2, D / 2), slot="seat", w=(0.5, 0.9),
                  d=(0.5, 0.9), h=(0.5, 1.05), role="textile")
        cx, cy = pt(R, wall, s0 + 0.45, 0.95)
        RM.seat(R, "cushion", cx, cy, 0.3)
        R.lamp_spots = [pt(R, wall, min(s1 - 0.2, s0 + 2.05), 0.3)]
    elif act == "music":
        o = wall_asset(R, "piano", "piano", wall, sc, gap=0.03, slot="piano", w=(1.0, 1.65), d=(0.4, 0.8), h=(0.85, 1.5))
        if o is not None:
            x, y = pt(R, wall, sc, o["size"][1] + 0.35)
            put_asset(R, "stool", "piano_stool", x, y, yaw_w + PI, w=(0.3, 0.7), h=(0.35, 0.6))
    else:
        o = wall_asset(R, "desk", "desk", wall, sc, gap=0.02, slot="desk", w=(0.85, 1.3), d=(0.45, 0.75), h=(0.6, 0.8),
                       top=True)
        if o is not None:
            R.desk_tops.append(R.tops[-1])
            x, y = pt(R, wall, sc, o["size"][1] + 0.4)
            put_asset(R, "chair", "desk_chair", x, y, yaw_w + PI, w=(0.35, 0.6), h=(0.6, 1.0))
            pw(R, B.shelf_wall(M, 1.0, 2, P.acc, P.seed, zgap=0.34), "wall_shelf", "shelf", wall, sc, z=1.25, gap=0.01,
               placement="wall_mounted")

    if P.flags.get("tent"):
        tp = B.tent(M, P, 0.6, 1.6)
        first_put(R, [R.proc(tp, "tent", "play_tent", x, y, 0.0) for (x, y) in ((3.6, 2.05), (2.75, 1.65), (3.2, 1.6),
                                                                               (2.3, 1.4))])
    if P.flags.get("rocking_horse"):
        rh = R.pick("rocking_horse", None)
        if rh is not None:
            first_put(R, [R.aobj(rh, "rocking_horse", x, y, yaw, 0.0, 1.0, None)
                          for (x, y, yaw) in ((3.3, 1.55, -0.6), (2.6, 1.3, 0.4), (3.6, 2.6, -1.2))])
    if P.decor.get("board"):
        bd = B.board(M, 1.0, 0.7, "chalk")
        first_put(R, [R.proc_wall(bd, "board", "board", w_, s_, z=1.0, gap=0.005, placement="wall_mounted")
                      for (w_, s_) in ((wall, sc), (2, 2.85), (3, 2.9))])
    if P.decor.get("textiles"):
        for k, (x, y) in enumerate(((2.25, 1.35), (2.85, 1.15))):
            RM.seat(R, "cushion", x, y, 0.4 * k)
    if P.flags.get("round") or P.decor.get("textiles"):
        put_asset(R, "bean_bag", "bean_bag", 3.65, 1.45, -0.5, role="textile")

    if sym:
        R.rug = (bl + 1.0, D / 2, 1.6, 2.0)
    elif lay == "zoned":
        R.rug = (3.2, 1.75, 1.7, 1.5)
        R.extra_rugs = [(1.05, 1.05, 1.5, 1.3), (bw + 0.45, D - 1.1, 0.75, 1.5)]
        if not P.rug:
            R.extra_rugs.insert(0, R.rug)
    else:
        R.rug = (2.55, 1.75, 2.1, 1.7)
    R.foam_area = (R.rug[0], R.rug[1], min(2.4, R.rug[2] + 0.4), min(2.0, R.rug[3] + 0.3))
    if P.floor.get("proc") == "foam":
        P.rug = None
    R.front_fill = [lambda R_: put_asset(R_, "bean_bag", "bean_bag", W - 0.65, 1.55, -0.6, role="textile"),
                    lambda R_: RM.seat(R_, "cushion", W - 0.5, 2.35, 0.3), fill_plant(W - 0.35, 1.15, (0.6, 1.3))]
    R.focus = [(2.2, 1.95)]
    R.lamp_spots = R.lamp_spots or [(W - 0.35, D - 0.35)]
    R.plant_spots = [(W - 0.35, 2.6), (0.35, 0.35)]
    R.art_spans += [(2, 2.35, 3.35, 1.6 if sto in ("open", "cubby") else 2.05), (2, 0.75, 2.05, 0.7)]
    R.art_cols = 3


OPS[("gallery", "furniture_arrangement")] = {
    "open_central_flow": "display fixtures in one line in front of the back wall; centre left open (at most one bench)",
    "perimeter_focused": "display fixtures and seating along the back and left walls",
    "zoned_clusters": "two clusters of display fixtures with seating on the floor, partitions set at right angles"}
OPS[("gallery", "display_fixtures")] = {
    "white_plinths": "four procedural white plinths (0.75-1.15 m) with sculpture assets on top",
    "glass_vitrines": "three procedural glass vitrines on white bases with objects inside",
    "freestanding_partitions": "two procedural 2.4 x 2.6 m freestanding walls with artworks on both faces"}
OPS[("gallery", "seating_integration")] = {
    "none_standing_only": "no seating",
    "minimal_bench_seating": "one or two gallery benches (JEV bench)",
    "lounge_conversation_pods": "sofa (JEV) + two armchairs (JEV) around a low table"}

GALLERY_ART = {
    "spaced": ([(2.4, 1.0, 1.6, 1.2), (6.0, 1.0, 1.6, 1.2)], [(1.6, 1.1, 1.15, 0.9), (5.1, 1.1, 1.0, 0.8)]),
    "row": ([(s, 1.05, 1.0, 1.25) for s in (1.2, 2.7, 4.2, 5.7, 7.2)], [(1.6, 1.05, 1.0, 1.25), (5.1, 1.05, 1.0, 1.2)]),
    "sym": ([(4.2, 1.05, 1.5, 1.15), (2.6, 0.95, 0.8, 0.62), (2.6, 1.75, 0.8, 0.62), (5.8, 0.95, 0.8, 0.62),
             (5.8, 1.75, 0.8, 0.62)], [(1.6, 1.1, 0.9, 0.7), (5.1, 1.1, 0.9, 0.7)]),
}


def gallery_salon():
    w2 = []
    sizes = [(0.9, 0.5), (0.6, 0.46), (1.0, 0.52), (0.7, 0.44), (0.8, 0.5)]
    for r, z in enumerate((0.82, 1.42, 2.02, 2.62)):
        for c, s in enumerate((1.35, 2.75, 4.2, 5.65, 7.05)):
            w, h = sizes[(r * 2 + c) % len(sizes)]
            w2.append((s + (0.1 if (r + c) % 2 else -0.1), z, w, h))
    w3 = [(s, z, 0.75 if (i % 2) else 0.6, 0.5) for i, (s, z) in enumerate(
        (sz for s in (1.0, 1.95) for sz in ((s, 1.0), (s, 1.6), (s, 2.2))))]
    return w2, w3


def gallery(R):
    hints(R)
    P, M = R.P, R.M
    W, D, H = R.W, R.D, R.H
    R.default_window = "blinds"
    window_treatment(R)
    R.hung = []
    fl = P.flags
    hang_k = fl.get("hang", "spaced")
    disp = kp(P, "display")
    arr = kp(P, "layout")["p"]
    seat_k = kp(P, "gseat")["kind"]
    frame = fl.get("frame", "thin")
    w2, w3 = gallery_salon() if hang_k == "salon" else GALLERY_ART[hang_k]
    fam = {"spaced": "abstract", "row": "abstract", "sym": "scenic"}.get(hang_k, "mixed")
    frames = ["gilded", "black", "wood", "white", "thin"]
    plights = []
    i = 0
    for wall, pieces in ((2, w2), (3, w3)):
        for (s, z, w, h) in pieces:
            fr = frames[i % len(frames)] if frame == "mixed" else frame
            if hang(R, wall, s, z, w, h, fr, i, RM.ART_KINDS[fam][i % len(RM.ART_KINDS[fam])]) is not None:
                plights.append((wall, s, z + h + 0.05, min(0.9, w * 0.6)))
            i += 1
    if fl.get("rails"):
        drops = [(W / 2 - s, z + h, w) for (s, z, w, h) in w2]
        pw(R, rail_wires(M, W - 0.2, 3.2, drops), "hanging_rail", "rail", 2, W / 2, z=min(z + h for (s, z, w, h) in w2) + 0.01,
           gap=0.005, placement="wall_mounted")
    R.picture_light_spots = plights
    if fl.get("lights") and "picture_lights" not in P.fx_kinds:
        P.fx_kinds.append("picture_lights")

    spots = {"open": [(1.5, D - 1.4), (3.3, D - 1.4), (5.1, D - 1.4), (6.9, D - 1.4)],
             "perimeter": [(1.9, D - 1.25), (4.2, D - 1.25), (6.5, D - 1.25), (1.3, 1.6)],
             "zoned": [(2.1, 4.4), (3.1, 3.5), (5.7, 2.3), (6.6, 3.3)]}[arr]
    kind = disp["kind"]
    if kind == "plinths":
        for k, (x, y) in enumerate(spots[:disp["n"]]):
            h = (0.95, 1.1, 0.8, 1.05)[k % 4]
            o = R.put(R.proc(B.plinth(M, 0.5, h), "plinth", "plinth", x, y, 0.0))
            if o is not None:
                t = add_top(R, o, 0.44, 0.44, h, 0.75)
                R.tops.pop()
                sa = R.pick("sculpture", None, w=(0.12, 0.45), d=(0.08, 0.45), h=(0.25, 0.75))
                on_top(R, t, sa, "sculpture")
    elif kind == "vitrines":
        for k, (x, y) in enumerate(spots[:disp["n"]]):
            o = R.put(R.proc(B.vitrine(M, 0.9, 0.55, 1.55), "vitrine", "display_case", x, y, 0.0))
            if o is not None:
                ia = R.pick(("vase", "sculpture", "globe")[k % 3], None, w=(0.1, 0.5), d=(0.08, 0.4), h=(0.15, 0.5))
                if ia is not None:
                    sc_ = min(1.0, R.fit_scale(ia, 0.6, 0.4, 0.5, lo=0.4, hi=1.0))
                    R.put(R.aobj(ia, "exhibit", x, y, 0.0, 0.91, sc_, None, nest=[o["id"]], placement="on_top"))
    else:
        pp = {"open": [(2.6, D - 2.3, 0.0), (5.8, D - 2.3, 0.0)], "perimeter": [(2.9, D - 1.75, PI / 2), (5.9, D - 1.75, PI / 2)],
              "zoned": [(2.6, 3.5, PI / 2), (5.7, 2.9, 0.0)]}[arr]
        for k, (x, y, yaw) in enumerate(pp):
            o = R.put(R.proc(B.partition(M, 2.4, 2.6, P.wall_hex), "partition", "partition", x, y, yaw))
            if o is None:
                continue
            for side in (-1, 1):
                ph = 0.9 if hang_k != "salon" else 0.6
                p = B.painting(M, 1.2 if hang_k != "salon" else 0.7, ph, frame if frame != "mixed" else frames[k + side],
                               RM.art_cols(P, 10 + k * 2 + side), P.seed * 100 + 40 + k * 2 + side,
                               RM.ART_KINDS[fam][(k + side) % len(RM.ART_KINDS[fam])])
                lo, hi = p.bbox()
                off = 0.07 + 0.005 + (hi[1] - lo[1]) / 2
                dx, dy = B.rot(0, side * off, yaw)
                R.put(p.to_object(R.nid("art"), "painting", round(x + dx, 4), round(y + dy, 4),
                                  round(yaw + (PI if side > 0 else 0.0), 5), 1.1, nest=[o["id"]], placement="wall_mounted"))

    if seat_k == "benches":
        ba = R.pick("bench", "bench", w=(1.2, 2.0), d=(0.35, 0.7), h=(0.35, 0.55))
        bspots = {"open": [(4.2, 3.0)], "perimeter": [(4.2, D - 2.6), (2.3, 2.7)], "zoned": [(2.7, 2.35), (5.6, 4.1)]}[arr]
        for (x, y) in bspots:
            if ba is not None:
                put_asset(R, "bench", "bench", x, y, PI if arr != "zoned" else 0.0, a=ba, role="textile2")
    elif seat_k == "pods":
        cx, cy = {"open": (4.4, 2.6), "perimeter": (5.5, 2.1), "zoned": (4.6, 1.9)}[arr]
        put_asset(R, "sofa", "sofa", cx, cy - 0.95, PI, slot="sofa", w=(1.6, 2.4), d=(0.7, 1.1), h=(0.6, 1.0), role="textile")
        ca = R.pick("armchair", "chair", w=(0.6, 1.0), d=(0.6, 1.0), h=(0.6, 1.1))
        for sgn in (-1, 1):
            if ca is not None:
                put_asset(R, "armchair", "armchair", cx + sgn * 1.3, cy + 0.15, -sgn * PI / 2, a=ca, role="textile2")
        put_asset(R, "coffee_table", "coffee_table", cx, cy, 0.0, w=(0.7, 1.3), d=(0.45, 1.0), h=(0.3, 0.5), top=True)
        R.rug = (cx, cy - 0.2, 3.2, 2.4)

    dec = P.decor
    if dec.get("floor_sculpt"):
        for (x, y) in ((W - 1.5, 2.3), (1.7, 1.3), (4.3, 1.4))[:dec["floor_sculpt"]]:
            sa = R.pick("sculpture", None, w=(0.3, 1.3), d=(0.3, 1.3), h=(0.9, 2.3))
            if sa is not None:
                first_put(R, [R.aobj(sa, "floor_sculpture", x + dx, y, 0.3, 0.0, 1.0, None) for dx in (0.0, 0.6, -0.6)])
    if dec.get("screens"):
        cols = [P.acc[0], P.acc[1], P.acc[2], "#f4f4f2"]
        for k, (w_, s_, sw_) in enumerate(((3, 0.55, 0.8), (3, 6.0, 0.7), (2, 0.45, 0.65))):
            pw(R, B.screen(M, sw_, sw_ * 0.6, cols, P.seed + k), "screen", "screen", w_, s_, z=1.25, gap=0.01,
               placement="wall_mounted")
    if dec.get("cats", {}).get("chest_trunk"):
        wall_asset(R, "chest_trunk", "trunk", 3, 6.0, gap=0.03, w=(0.6, 1.0), h=(0.4, 0.8), top=True)
        wall_asset(R, "wall_clock", "wall_clock", 3, 5.95, gap=0.01, z=1.45, w=(0.25, 0.6), h=(0.25, 0.7),
                   placement="wall_mounted")
        wall_asset(R, "side_table", "console", 2, 8.05, gap=0.02, w=(0.4, 0.7), h=(0.6, 0.9), top=True)
    if dec.get("cats", {}).get("plant", 0) >= 6:
        for (x, y) in ((0.5, D - 0.5), (W - 0.5, D - 0.5), (0.55, 0.55), (W - 0.6, 1.6), (4.2, 0.6)):
            a = R.pick("plant", None, w=(0.4, 1.2), h=(1.2, 2.3), k=0)
            put_asset(R, "plant", "plant", x, y, 0.0, a=a, fit=(1.0, 1.0, 2.0))
    def more_display(R_):
        if kind == "plinths":
            o = R_.put(R_.proc(B.plinth(M, 0.5, 1.0), "plinth", "plinth", 6.1, 2.2, 0.0))
            if o is not None:
                on_top(R_, add_top(R_, o, 0.44, 0.44, 1.0, 0.75), R_.pick("sculpture", None, w=(0.12, 0.45), h=(0.25, 0.75)),
                       "sculpture")
                R_.tops.pop()
        elif kind == "vitrines":
            R_.put(R_.proc(B.vitrine(M, 0.9, 0.55, 1.55), "vitrine", "display_case", 6.1, 2.3, 0.0))
    R.front_fill = [more_display, fill_plant(W - 0.5, 1.6, (1.2, 2.2))]
    R.focus = [(W / 2, D / 2)]
    R.lamp_spots = [(0.45, D - 0.45), (W - 0.45, D - 0.45), (0.45, 0.5)]
    R.plant_spots = [(0.5, D - 0.5), (W - 0.5, D - 0.5), (W - 0.6, 1.6)]
    R.art_spans = []
    R.sconce_spots = []


OPS[("library", "shelving_configuration")] = {
    "floor_to_ceiling_built_ins": "procedural full-height bookcases filled with books along the left wall and between/beside the windows",
    "modular_freestanding_units": "four procedural freestanding bookcases of different heights (1.25-2.25 m) with gaps",
    "floating_wall_shelves": "procedural floating shelf groups (four shelves each) on the left wall and between the windows",
    "central_island_stacks": "two double-sided low bookcase blocks (1.3 m) in the middle of the room",
    "ladder_accessible_high_tiers": "full-height built-ins + brass rail + rolling library ladder (JEV)"}
OPS[("library", "seating_arrangement")] = {
    "centralized_reading_cluster": "four armchairs around a round table in the middle",
    "perimeter_window_nooks": "procedural upholstered window seats with cushions under both windows",
    "individual_study_carrels": "three procedural study carrels (side and back panels) in a row, each with a chair",
    "open_lounge_zones": "two lounge zones: sofa + armchair + coffee table, and two armchairs + side table"}
OPS[("library", "workspace_integration")] = {
    "dedicated_desk_area": "desk (catalogue) + office chair + desk lamp",
    "shared_collaboration_table": "procedural 2.2 x 0.95 m table with six chairs",
    "no_workspace_focus": "no desk or work table"}
OPS[("library", "wall_material_finish")] = {
    "smooth_painted_drywall": "walls in the palette paint",
    "textured_wallpaper": "procedural damask-like wallpaper pattern on the back and left walls",
    "exposed_brick": "wall texture = JEV choice (Bricks)",
    "wood_paneling": "wall texture = JEV choice (Wood/Planks/PaintedWood)",
    "acoustic_fabric_panels": "procedural grids of fabric panels in the palette colours on the back and left walls"}


def library(R):
    hints(R)
    P, M = R.P, R.M
    W, D, H = R.W, R.D, R.H
    shelf = kp(P, "shelving")["kind"]
    lay = kp(P, "layout")["p"]
    wsk = kp(P, "workspace")["kind"]
    R.default_window = "curtain"
    if lay == "window" or shelf in ("builtin", "ladder", "floating"):
        R.window_force = "sheer" if P.light.get("sheer") and lay != "window" else "roman"
        R.short_curtains = True
    window_treatment(R)
    R.hung = []
    st = style(P)
    car = M.paint(B.hexmix(P.wall_hex, "#ffffff", 0.5), 0.5) if st in ("modern_minimalist", "scandinavian") else \
        M.paint("#1e1f22", 0.5) if st == "industrial" else M.wood()
    accent = "shelf_lights" in P.fx_kinds
    R.shelf_light_spots = []
    bcases = []

    def wall_case(wall, s, w, h, idx, deco=0.3):
        p = B.bookcase(M, w, h, 0.38, max(2, round(h / 0.36)), P.acc, P.seed + idx, carcass=car, fill=0.9, deco=deco)
        o = pw(R, p, "bookcase", "bookshelf", wall, s, gap=0.005)
        if o is not None:
            bcases.append((wall, s, w, h))
            if h < H - 0.25:
                R.shelf_light_spots.append((wall, s, h + 0.02, w - 0.2))
            if h < 2.1:
                add_top(R, o, w - 0.12, 0.3, h, 0.5)
        return o

    free_w2 = [(2.55, 3.85), (0.05, 1.15), (5.25, 6.0)]
    if shelf in ("builtin", "ladder"):
        hb = H - 0.32 if accent else H - 0.05
        for k in range(5):
            wall_case(3, 0.6 + k * 1.0, 0.99, hb, k)
        for k, (a, b) in enumerate(free_w2):
            wall_case(2, (a + b) / 2, b - a - 0.02, hb, 10 + k)
        free_w2 = []
        if shelf == "ladder":
            rp = core.Parts()
            rp.mat("m", **M.metal("brass"))
            rp.cyl([0, 0, 0.015], 0.015, 4.9, "m", ax="x")
            pw(R, rp, "ladder_rail", "rail", 3, D / 2, z=2.25, gap=0.39, placement="wall_mounted")
            la = R.pick("ladder", "ladder", w=(0.3, 0.9), h=(2.0, 3.0))
            if la is not None:
                first_put(R, [R.asset_wall(la, "ladder", 3, s, gap=0.43) for s in (1.6, 3.1, 4.1)])
    elif shelf == "modular":
        for k, (s, w, h) in enumerate(((0.65, 0.9, 1.3), (1.75, 0.8, 2.05), (2.95, 1.0, 1.65), (4.15, 0.8, 2.25))):
            wall_case(3, s, w, h, k, deco=0.45)
        wall_case(2, 3.2, 0.9, 0.95, 9, deco=0.5)
        free_w2 = [(0.05, 1.15), (5.25, 6.0)]
    elif shelf == "floating":
        for k, s in enumerate((1.05, 2.6, 4.15)):
            p = B.shelf_wall(M, 1.3, 4, P.acc, P.seed + k, zgap=0.38, d=0.26, mat=car, brackets=st == "industrial")
            if pw(R, p, "wall_shelves", "shelf", 3, s, z=0.95, gap=0.005, placement="wall_mounted") is not None:
                bcases.append((3, s, 1.3, 2.45))
                R.shelf_light_spots.append((3, s, 2.55, 1.0))
        p = B.shelf_wall(M, 1.2, 4, P.acc, P.seed + 5, zgap=0.38, d=0.26, mat=car)
        pw(R, p, "wall_shelves", "shelf", 2, 3.2, z=1.05, gap=0.005, placement="wall_mounted")
    else:
        for k, cx in enumerate((2.15, 4.35)):
            for side in (-1, 1):
                p = B.bookcase(M, 1.8, 1.3, 0.32, 4, P.acc, P.seed + 20 + k * 2 + side, carcass=car, fill=0.9, deco=0.3)
                lo_, hi_ = p.bbox()
                o = R.put(R.proc(p, "island_stack", "bookshelf", cx, 2.85 + side * ((hi_[1] - lo_[1]) / 2 + 0.006),
                                 0.0 if side < 0 else PI))
                if o is not None and side < 0:
                    add_top(R, o, 1.6, 0.5, 1.3, 0.5, dy=0.15)
                    R.shelf_light_spots = []

    mid = (2.5, 2.65) if shelf != "island" else (2.3, 1.25)
    if lay == "cluster":
        cx, cy = mid
        tb = R.put(R.proc(B.table_proc(M, 0.8, 0.8, 0.56, top=M.wood(), round_=True), "reading_table", "coffee_table",
                          cx, cy, 0.0))
        add_top(R, tb, 0.5, 0.5, 0.56, 0.5)
        ca = R.pick("armchair", None, w=(0.6, 0.95), d=(0.6, 0.95), h=(0.6, 1.15))
        chairs_around(R, ca, cx, cy, 4, 1.0, "armchair", a0=PI / 4, role="textile")
        R.rug = (cx, cy, 2.9, 2.6)
        R.lamp_spots = [(cx - 1.35, cy + 1.0), (cx + 1.35, cy - 1.0)]
    elif lay == "window":
        for k, s in enumerate((1.85, 4.55)):
            p = B.window_seat(M, P, 1.25, 0.5, 0.45)
            pw(R, p, "window_seat", "window_seat", 2, s, gap=0.005, ko_ok=True)
        R.reading_spots = [(2, s, 1.45) for s in (0.85, 2.85, 3.55, 5.55)]
        R.rug = (W / 2, 3.6, 3.6, 1.6)
        R.lamp_spots = [(0.95, D - 0.75), (W - 0.75, D - 0.75)]
    elif lay == "carrels":
        ch = R.pick("chair", None, w=(0.4, 0.62), d=(0.4, 0.65), h=(0.75, 1.05))
        if shelf != "island":
            for x in (2.05, 3.2, 4.35):
                o = R.put(R.proc(B.carrel(M), "carrel", "desk", x, 2.75, 0.0))
                if o is not None:
                    R.desk_tops.append(add_top(R, o, 0.7, 0.35, 0.75, 0.6, dy=0.08))
                    if ch is not None:
                        put_asset(R, "chair", "carrel_chair", x, 2.75 - 0.31 - 0.32, PI, a=ch)
        else:
            for s in (1.5, 2.65, 3.8):
                o = pw(R, B.carrel(M), "carrel", "desk", 1, s, gap=0.005)
                if o is not None:
                    R.desk_tops.append(add_top(R, o, 0.7, 0.35, 0.75, 0.6, dy=0.08))
                    if ch is not None:
                        x, y = pt(R, 1, s, 0.62 + 0.32)
                        put_asset(R, "chair", "carrel_chair", x, y, PI / 2, a=ch)
        R.rug = None
        R.lamp_spots = [(0.75, 0.6)]
    else:
        za, zb = ((2.0, 2.45), (4.75, 2.9)) if shelf != "island" else ((1.8, 1.3), (4.3, 1.4))
        isl = shelf == "island"
        put_asset(R, "sofa", "sofa", za[0], za[1] + (-0.8 if isl else 0.8), PI if isl else 0.0, w=(1.5, 2.2), d=(0.7, 1.05),
                  h=(0.6, 1.0), role="textile")
        put_asset(R, "coffee_table", "coffee_table", za[0], za[1], 0.0, w=(0.6, 1.2), d=(0.4, 0.8), h=(0.3, 0.5), top=True)
        put_asset(R, "armchair", "armchair", za[0] + 1.3, za[1] - 0.1, -PI / 2, w=(0.6, 0.95), d=(0.6, 0.95), h=(0.6, 1.1),
                  role="textile2")
        ca = R.pick("armchair", None, w=(0.6, 0.95), d=(0.6, 0.95), h=(0.6, 1.15))
        if ca is not None:
            for sgn in (-1, 1):
                put_asset(R, "armchair", "armchair", zb[0] + sgn * 0.78, zb[1], B.yaw_to(zb[0] + sgn * 0.78, zb[1], zb[0], zb[1] - 1.2),
                          a=ca, role="textile")
        o = put_asset(R, "side_table", "side_table", zb[0], zb[1] + 0.2, 0.0, w=(0.3, 0.45), d=(0.3, 0.45), h=(0.4, 0.65),
                      top=True)
        if o is not None:
            R.lamp_tops.append(R.tops[-1])
        R.rug = (za[0], za[1] + 0.25, 2.6, 2.0)
        R.extra_rugs = [(zb[0], zb[1], 1.9, 1.5)] if P.flags.get("rugs", 1) >= 2 else []
        R.lamp_spots = [(za[0] - 1.45, za[1] + 0.9)]

    if wsk == "desk":
        da = R.pick("desk", None, w=(1.0, 1.6), d=(0.5, 0.8), h=(0.7, 0.8))
        if da is not None:
            cands = [(2, (a + b) / 2) for (a, b) in free_w2 if b - a >= da["size_w_m"] + 0.04] + [(1, 2.9), (1, 3.9), (3, 4.55)]
            o = first_put(R, [R.asset_wall(da, "desk", w_, s_, gap=0.02) for (w_, s_) in cands])
            if o is not None:
                R.desk_tops.append(add_top(R, o, o["size"][0] - 0.1, o["size"][1] - 0.1, o["size"][2], 0.6))
                fx_, fy_ = B.rot(0, -(o["size"][1] / 2 + 0.38), o["yaw"])
                put_asset(R, "office_chair", "desk_chair", o["x"] + fx_, o["y"] + fy_, o["yaw"] + PI, w=(0.5, 0.75), h=(0.8, 1.3))
    elif wsk == "table":
        ch = R.pick("chair", None, w=(0.4, 0.6), d=(0.4, 0.65), h=(0.75, 1.05))
        tp = B.table_proc(M, 2.2, 0.95, 0.75, top=M.wood(), legs=M.wood() if st != "industrial" else M.metal("black"))
        cands = [(4.2, 1.3, 0.0), (3.4, 1.25, 0.0), (4.6, 3.3, PI / 2), (3.3, 3.9, 0.0)]
        t = first_put(R, [R.proc(tp, "work_table", "dining_table", x, y, yaw) for (x, y, yaw) in cands])
        if t is not None:
            add_top(R, t, 2.0, 0.75, 0.75, 0.5)
            R.desk_tops.append(R.tops[-1])
            table_set(R, t["x"], t["y"], t["yaw"], 2.2, 0.95, 6, ch)
            R.pendant_line = [(t["x"] - 0.7, t["y"]), (t["x"] + 0.7, t["y"])] if abs(t["yaw"]) < 0.1 else \
                [(t["x"], t["y"] - 0.7), (t["x"], t["y"] + 0.7)]

    dec = P.decor
    cats = dec.get("cats", {})
    if cats.get("grandfather_clock"):
        first_put(R, [R.asset_wall(R.pick("grandfather_clock", None, h=(1.5, 2.1)), "grandfather_clock", w_, s_, gap=0.02)
                      for (w_, s_) in ((2, 5.62), (2, 0.6), (1, 3.4), (1, 4.6))])
    if cats.get("chest_trunk"):
        tr = R.pick("chest_trunk", None, w=(0.6, 1.1), h=(0.4, 0.8))
        o = first_put(R, [R.asset_wall(tr, "trunk", w_, s_, gap=0.03) for (w_, s_) in ((1, 2.0), (1, 4.3), (2, 3.2))])
        if o is not None:
            add_top(R, o, o["size"][0] - 0.1, o["size"][1] - 0.1, o["size"][2], 0.5)
    if cats.get("wall_clock"):
        first_put(R, [R.asset_wall(R.pick("wall_clock", None, w=(0.25, 0.6), h=(0.25, 0.7)), "wall_clock", w_, s_, gap=0.01,
                                   z=2.15, placement="wall_mounted") for (w_, s_) in ((2, 3.2), (1, 2.6), (2, 0.6))])
    for k in range(dec.get("pedestals", 0)):
        pa = R.pick("pedestal", None, w=(0.3, 0.7), d=(0.3, 0.7), h=(0.8, 1.25))
        o = first_put(R, [R.aobj(pa, "pedestal", x, y, 0.0, 0.0, 1.0, None) if pa else
                          R.proc(B.plinth(M, 0.45, 1.0, B.hexmix(P.wall_hex, "#ffffff", 0.6)), "pedestal", "plinth", x, y, 0.0)
                          for (x, y) in ((W - 0.5, 2.3 + 1.0 * k), (3.2, D - 0.6 - 0.0 * k), (W - 0.5, 1.6 + 2.2 * k))])
        if o is not None:
            t = add_top(R, o, o["size"][0] - 0.05, o["size"][1] - 0.05, o["size"][2], 0.7)
            R.tops.pop()
            on_top(R, t, R.pick("sculpture", None, w=(0.12, 0.45), h=(0.3, 0.7)), "sculpture")
    if P.walls.get("panels"):
        cols = [B.hexmix(c, "#808080", 0.25) for c in P.acc]
        felt = lambda c: M.fabric(c, "felt", 0.5)
        for (a, b) in ((2.55, 3.85), (0.05, 1.15), (5.25, 6.35)):
            R.put(R.proc_wall(B.panel_grid(M, b - a - 0.06, 1.6, cols, 2, 2, depth=0.05, mat_fn=felt), "acoustic_panel",
                              "wall_panel", 2, (a + b) / 2, z=1.0, gap=0.002, layer="skin", placement="wall_mounted"))
        for s in (1.3, 3.9):
            R.put(R.proc_wall(B.panel_grid(M, 2.2, 1.6, cols, 3, 2, depth=0.05, mat_fn=felt), "acoustic_panel", "wall_panel",
                              3, s, z=1.0, gap=0.002, layer="skin", placement="wall_mounted"))
    def globe_table(R_):
        o = wall_asset(R_, "side_table", "globe_table", 1, 1.9, w=(0.4, 0.7), d=(0.35, 0.7), h=(0.5, 0.8), top=True)
        if o is not None:
            on_top(R_, R_.tops[-1], R_.pick("globe", None, w=(0.2, 0.5), h=(0.25, 0.6)), "globe")
    R.front_fill = [globe_table, fill_plant(W - 0.45, 1.25, (1.0, 1.9)), fill_plant(4.2, 0.45, (0.7, 1.4))]
    R.focus = [mid]
    R.plant_spots = [(W - 0.45, D - 0.45), (0.85, D - 0.75), (W - 0.45, 1.3), (0.6, 0.5)]
    R.art_spans = [(2, a, b, 0.95) for (a, b) in free_w2] + [(1, 1.3, 4.6, 0.95)]
    if shelf in ("modular", "island"):
        R.art_spans.insert(0, (3, 0.2, 5.0, 2.3 if shelf == "modular" else 0.95))
    R.sconce_spots = [(2, (a + b) / 2, 2.0) for (a, b) in free_w2] + [(1, 2.0, 2.0), (1, 4.0, 2.0)]


OPS[("waiting_room", "seating_layout")] = {
    "circular_arrangement": "eight chairs on a 1.4 m ring facing a central planter on a low round table",
    "linear_wall_seating": "rows of chairs with side tables along the back and right walls",
    "clustered_pods": "three groups of three chairs around a side table",
    "individual_isolated_chairs": "six chairs spaced on a grid, each with its own side table",
    "bench_style_row": "three parallel benches (JEV) facing the reception desk",
    "l_shaped_conversation": "procedural L-shaped sofa in the back-left corner with a coffee table and an armchair"}
OPS[("waiting_room", "wall_decoration")] = {
    "minimalist_art": "two large artworks on the back wall",
    "nature_photography": "five landscape prints in a row on the back wall",
    "abstract_geometric": "four geometric-pattern artworks in a 2 x 2 grid on the back wall",
    "living_green_wall": "procedural 3.2 x 1.5 m moss/plant wall on the back wall",
    "framed_gallery_cluster": "twelve frames in a 4 x 3 cluster on the back wall"}
OPS[("waiting_room", "accessory_theme")] = {
    "reading_magazines_plants": "two procedural magazine racks with magazines, books on the tables, plants",
    "statement_sculpture": "one large floor sculpture (catalogue, 1.0-2.3 m) at the room centre-back",
    "modular_side_tables": "four extra side tables among the seats",
    "interactive_digital_display": "procedural lit wall screen (1.4 x 0.8 m) on the back wall",
    "artisan_pottery_books": "procedural open shelf unit with pottery and books on the back wall"}
OPS[("waiting_room", "acoustic_treatment")] = {
    "fabric_acoustic_panels": "procedural grid of fabric panels in the palette colours behind the reception desk",
    "wood_slats_diffusers": "procedural vertical wood-slat cladding behind the reception desk",
    "open_minimal": "no acoustic treatment",
    "cork_textured_walls": "cork wall cladding (ambientCG Cork002) behind the reception desk"}


def waiting_room(R):
    hints(R)
    P, M = R.P, R.M
    W, D, H = R.W, R.D, R.H
    st = style(P)
    R.default_window = "blinds" if st in ("modern", "industrial", "modern_minimalist") else "curtain"
    window_treatment(R)
    R.hung = []
    lay = kp(P, "layout")["p"]
    wd = kp(P, "walldeco")
    ac = kp(P, "acoustic")["kind"]
    dec = P.decor
    fl = P.flags
    ex = (lambda a: 2.0 if a.get("jev_material") == "glass" else 0.0) if fl.get("glass") else \
        (lambda a: 2.0 if a.get("jev_material") == "stone" else 0.0) if fl.get("stone") else None


    kit = waiting_kit(P, M)
    seat_ex = (lambda a: kit["seat"].get(a.get("jev_material"), 0.0)) if kit else None

    def side(px, py, top=True):
        if kit is None:
            return put_asset(R, "side_table", "side_table", px, py, 0.0, a=ta, top=top)
        o = R.put(R.proc(kit_table(M, kit, 0.5, 0.5, 0.52, True), "side_table", "side_table", px, py, 0.0))
        if o is not None and top:
            R.tops.append(dict(R.top_of(o), id=o["id"]))
        return o

    def coffee(px, py, w, d, **kw):
        if kit is None:
            return put_asset(R, "coffee_table", "coffee_table", px, py, 0.0, w=(0.6, w), d=(0.4, d), h=(0.3, 0.5),
                             top=True, extra=ex, **kw)
        o = R.put(R.proc(kit_table(M, kit, w, d, 0.42), "coffee_table", "coffee_table", px, py, 0.0, **kw))
        if o is not None:
            R.tops.append(dict(R.top_of(o), id=o["id"]))
        return o

    if ac == "fabric":
        cols = [B.hexmix(c, "#7a7a7a", 0.2) for c in P.acc]
        felt = lambda c: M.fabric(c, "felt", 0.5)
        R.put(R.proc_wall(B.panel_grid(M, 2.8, 1.6, cols, 4, 2, depth=0.05, mat_fn=felt), "acoustic_panel", "wall_panel", 2,
                          1.5, z=1.0, gap=0.002, layer="skin", placement="wall_mounted"))
    elif ac == "slats":
        R.put(R.proc_wall(B.slats(M, 2.8, H - 0.1), "slat_wall", "wall_panel", 2, 1.5, z=0.05, gap=0.002, layer="skin",
                          placement="wall_mounted"))
    elif ac == "cork":
        skin_wall(R, 2, M.acg("acg:Cork002", 0.6), z0=0.0, z1=H - 0.005, s0=0.0, s1=2.95, base="cork_wall")
    if fl.get("concrete"):
        skin_wall(R, 3, M.acg("acg:Concrete034", 2.0), base="concrete_wall")

    ra = R.pick("reception_desk", None, w=(1.5, 2.6), d=(0.6, 0.95), h=(0.75, 1.2)) if kit is None else None
    rx, ry = W - 1.55, D - 1.25
    rec = put_asset(R, "reception_desk", "reception", rx, ry, 0.0, a=ra, top=True) if ra else None
    if rec is None:
        rp = counter_desk(M, P, 2.2, 0.75, 1.08, kit["front"] if kit else (
            M.gloss(B.hexmix(P.acc[0], "#ffffff", 0.3)) if fl.get("gloss") else front_mat(P, M)),
            top=kit["top"] if kit else None)
        rec = R.put(R.proc(rp, "reception", "reception_desk", rx, ry, 0.0))
        if rec is not None:
            add_top(R, rec, 1.6, 0.3, 1.1, 0.45, dy=-0.2)
    if rec is not None:
        ca = R.pick("computer", None, w=(0.25, 0.7), h=(0.25, 0.6))
        t = R.tops[-1] if R.tops and R.tops[-1]["id"] == rec["id"] else None
        if t is not None:
            on_top(R, t, ca, "computer", frac=0.4)
        sc_a = R.pick("office_chair", None, w=(0.5, 0.75), d=(0.5, 0.72), h=(0.8, 1.25))
        if sc_a is not None:
            put_asset(R, "office_chair", "staff_chair", rx, D - sc_a["size_d_m"] / 2 - 0.04, 0.0, a=sc_a)

    sa = R.pick("armchair", None, w=(0.55, 0.8), d=(0.55, 0.85), h=(0.7, 1.05), extra=seat_ex) or \
        R.pick("chair", None, w=(0.45, 0.7), d=(0.45, 0.75), h=(0.75, 1.05), extra=seat_ex)
    ta = R.pick("side_table", None, w=(0.35, 0.6), d=(0.35, 0.6), h=(0.4, 0.65), extra=ex)
    cx, cy = 2.6, 2.4
    if sa is None:
        lay = "none"
    if lay == "none":
        pass
    elif lay == "circle":
        R.put(R.proc(kit_table(M, kit, 1.0, 1.0, 0.42, True) if kit else B.table_proc(M, 1.0, 1.0, 0.42, top=M.wood(), round_=True),
                     "round_table", "coffee_table", cx, cy, 0.0))
        pa = R.pick("plant", None, w=(0.4, 0.9), h=(0.8, 1.6))
        if pa is not None and R.objs[-1]["id"].startswith("round_table"):
            sc_ = min(1.0, R.fit_scale(pa, 0.8, 0.8, 1.3, lo=0.5, hi=1.0))
            R.put(R.aobj(pa, "planter", cx, cy, 0.0, 0.42, sc_, None, on=R.objs[-1]["id"], placement="on_top"))
        chairs_around(R, sa, cx, cy, 8, 1.4, "chair", a0=PI / 8, role="textile")
        R.rug = (cx, cy, 3.6, 3.6)
    elif lay == "linear":
        for k, x in enumerate((0.8, 1.55, 2.3, 3.05)):
            put_asset(R, sa["type"], "chair", x, D - sa["size_d_m"] / 2 - 0.05, 0.0, a=sa, role="textile")
        o = side(3.6, D - 0.35)
        for k, y in enumerate((1.3, 2.05, 2.8)):
            put_asset(R, sa["type"], "chair", W - sa["size_d_m"] / 2 - 0.05, y, -PI / 2, a=sa, role="textile")
        side(W - 0.32, 3.35)
        coffee(2.2, 3.7, 1.2, 0.6)
        R.rug = (2.0, 3.9, 3.4, 1.8)
        cx, cy = 2.4, 3.4
    elif lay == "pods":
        for (px, py) in ((1.5, 3.7), (3.6, 2.3), (1.4, 1.35)):
            o = side(px, py)
            chairs_around(R, sa, px, py, 3, 0.78, "chair", a0=PI / 2, role="textile")
        R.rug = (2.5, 2.5, 4.0, 3.4)
    elif lay == "isolated":
        for (px, py) in ((1.0, 3.75), (2.45, 3.75), (3.9, 3.75), (1.0, 1.75), (2.45, 1.75), (3.9, 1.75)):
            yaw = B.yaw_to(px, py, rx, ry - 1.5)
            put_asset(R, sa["type"], "chair", px, py, yaw, a=sa, role="textile")
            dx, dy = B.rot(0.62, 0.0, yaw)
            side(px + dx, py + dy)
        R.rug = None
    elif lay == "benches":
        ba = R.pick("bench", "bench", w=(1.3, 2.2), d=(0.35, 0.7), h=(0.35, 0.9))
        for y in (1.45, 2.45, 3.45):
            if ba is not None:
                put_asset(R, "bench", "bench", 2.5, y, PI, a=ba, role="textile")
        R.rug = None
        cx, cy = 2.5, 2.45
    else:
        sp = B.sofa_proc(M, P, "L", 2.6, 2.0)
        so = R.put(R.proc(sp, "sectional", "sofa", 0.37 + 1.3, D - 1.02, 0.0))
        nest = {"nest": [so["id"]]} if so else {}
        coffee(0.37 + 1.55, D - 1.35, 1.0, 0.6, **nest)
        put_asset(R, sa["type"], "chair", 2.05, 2.55, 0.0 + PI, a=sa, role="textile2")
        R.rug = (1.95, D - 1.45, 2.8, 2.2)
        cx, cy = 1.95, D - 1.45
    if lay != "isolated":
        for (px, py) in ((W - 0.35, 1.45), (0.9, 0.45)):
            if dec.get("side_tables"):
                side(px, py)
    if dec.get("side_tables"):
        for (px, py) in ((cx + 1.0, cy - 1.95), (cx - 1.35, cy - 1.9), (4.6, 2.6), (4.65, 1.5)):
            o = put_asset(R, "side_table", "side_table", px, py, 0.0, a=R.pick("side_table", None, w=(0.35, 0.7), h=(0.35, 0.65),
                                                                               extra=ex), top=True)

    kind = wd["kind"]
    if kind == "green":
        pw(R, B.green_wall(M, 3.2, 1.5, P.seed), "green_wall", "green_wall", 2, 4.85, z=1.1, gap=0.005,
           placement="wall_mounted")
    else:
        n = wd["n_art"]
        fam = {"large": "abstract", "photo": "scenic", "geo": "abstract", "cluster": "mixed"}[kind]
        frame = {"large": "thin", "photo": "black", "geo": "white", "cluster": "wood"}[kind]
        if kind == "large":
            pieces = [(4.0, 1.15, 1.3, 1.0), (5.75, 1.15, 1.3, 1.0)]
        elif kind == "photo":
            pieces = [(3.3 + k * 0.72, 1.35, 0.6, 0.45) for k in range(5)]
        elif kind == "geo":
            pieces = [(s, z, 0.7, 0.62) for z in (1.15, 1.9) for s in (4.3, 5.25)]
        else:
            pieces = [(3.45 + c * 0.82, 1.15 + r * 0.5, 0.6 if (r + c) % 2 else 0.5, 0.4 if (r + c) % 3 else 0.46)
                      for r in range(3) for c in range(4)]
        for i, (s, z, w, h) in enumerate(pieces[:n]):
            hang(R, 2, s, z, w, h, frame, i, RM.ART_KINDS[fam][i % len(RM.ART_KINDS[fam])])

    if dec.get("racks"):
        for k, (w_, s_) in enumerate(((1, 3.9), (2, 3.1), (1, 1.05), (3, 2.5))):
            if k >= 2 and sum(o["id"].startswith("mag_rack") for o in R.objs) >= dec["racks"]:
                break
            if sum(o["id"].startswith("mag_rack") for o in R.objs) < dec["racks"]:
                pw(R, B.mag_rack(M, P, 0.5, 0.9), "mag_rack", "magazine_rack", w_, s_, gap=0.02)
    if dec.get("big_sculpture"):
        sa2 = R.pick("sculpture", None, w=(0.4, 1.3), d=(0.3, 1.3), h=(1.0, 2.3))
        if sa2 is not None:
            first_put(R, [R.aobj(sa2, "floor_sculpture", x, y, 0.4, 0.0, 1.0, None)
                          for (x, y) in ((3.85, D - 0.85), (4.6, 2.7), (0.95, 0.95), (cx, cy))])
    if dec.get("screens"):
        cols = [P.acc[0], P.acc[1], P.acc[2], "#f4f4f2"]
        first_put(R, [R.proc_wall(B.screen(M, 1.4, 0.8, cols, P.seed), "screen", "screen", w_, s_, z=1.35, gap=0.01,
                                  placement="wall_mounted") for (w_, s_) in ((2, 1.5), (1, 2.6), (2, 6.0))])
    if dec.get("shelf"):
        p = B.bookcase(M, 1.2, 1.8, 0.36, 5, P.acc, P.seed, carcass=front_mat(P, M), fill=0.55, deco=0.7)
        o = first_put(R, [R.proc_wall(p, "pottery_shelf", "bookshelf", w_, s_) for (w_, s_) in ((2, 3.35), (1, 2.4), (2, 6.0))])
        add_top(R, o, 1.1, 0.3, 1.8, 0.5)
    if kit and kit.get("rug"):
        rx_, ry_, rw_, rd_ = R.rug if R.rug else (cx, cy, 4.0, 3.2)
        p = core.Parts()
        p.mat("r", **{"acg": "acg:Carpet013", "tile": [0.8, 0.8], "mul": B.rgb(B.hexmix(P.rug_hex, "#ffffff", 0.1)), "rough": 0.95})
        p.box([0, 0, 0.009], [min(rw_ + 0.6, W - 0.6), min(rd_ + 0.5, D - 0.8), 0.018], "r")
        R.put(R.proc(p, "soft_rug", "rug", rx_, ry_, 0.0, layer="floor"))
        R.rug = None
    R.front_fill = [fill_wall("water_dispenser", 1, 1.25, top=False), fill_wall("coat_rack", 1, 1.85, top=False, gap=0.05),
                    fill_plant(W - 0.45, 2.55, (1.0, 1.9)), fill_plant(4.6, 0.45, (0.8, 1.6))]
    R.focus = [(cx, cy)]
    R.pendant_line = [(cx - 0.9, cy), (cx + 0.9, cy)]
    R.lamp_spots = [(0.6, D - 0.45), (W - 0.4, 1.3), (0.6, 0.5)]
    R.plant_spots = [(0.55, D - 0.45), (W - 0.45, 1.25), (0.5, 2.5), (3.9, D - 0.4), (0.6, 0.45)]
    R.art_spans = [(1, 1.3, 3.5, 0.95), (2, 3.1, 6.6, 1.0)]
    R.sconce_spots = [(2, 3.1, 1.9), (2, 6.5, 1.9), (3, 2.7, 1.8), (1, 2.0, 1.8), (1, 3.6, 1.8)]


OPS[("gallery", "art_display_style")] = {
    "minimalist_white_cube": "white walls; four large thin-framed abstract works, widely spaced on the back and left walls",
    "eclectic_salon_hang": "26 frames of mixed sizes and frame types, floor to ceiling (salon hang) on the back and left walls",
    "industrial_raw": "seven unframed canvases in a row hung from a black wall rail by wires",
    "classic_gilded": "seven gilded frames hung symmetrically around a large central work, with brass picture lights"}
OPS[("gallery", "decorative_elements")] = {
    "botanical_living": "large floor plants in the corners and along the walls, small plants on tops",
    "abstract_sculptural": "two large floor sculptures (catalogue, 0.9-2.3 m) plus sculptures on the display tops",
    "vintage_artifacts": "chest trunk, wall clock, a console with a globe and a vase",
    "digital_media_screens": "three procedural lit screens (emissive panels) on the walls"}
OPS[("gallery", "lighting_temperature")] = {
    "cool_focused": "6000 K; one brass picture light above every artwork",
    "warm_ambient": "2700 K, 220 W ceiling; floor lamps in the corners",
    "natural_daylight_sim": "5200 K downlight grid; sheer curtains; 400 W window light"}
OPS[("library", "decorative_theme")] = {
    "botanical_and_greenery": "nine plants: floor plants and plants on shelf tops",
    "minimalist_and_uncluttered": "no decor items",
    "vintage_and_antique": "grandfather clock, chest trunk, wall clock, globe and vase",
    "geometric_and_abstract": "three abstract-pattern artworks and three sculptures",
    "cultural_and_artifacts": "two pedestals with sculptures, more sculptures and vases on tops"}
OPS[("children_room", "theme_style")] = {
    "Scandinavian Minimalist": "plain walls, light wood, a few toys and a basket",
    "Playful Cartoon": "dot-pattern wall band on the left wall, toys, bean bag",
    "Nature Explorer": "landscape mural band on the left wall, procedural play tent, plants, globe",
    "Modern Geometric": "checker-pattern wall band on the left wall, toys and geometric decor",
    "Vintage Storybook": "floral-pattern wall band on the left wall, rocking horse (catalogue), books"}
OPS[("children_room", "decor_focus")] = {
    "Framed Wall Art": "five framed pictures in a gallery grid above the bed",
    "Soft Toys & Textiles": "toys and cushions on tops, floor cushions, bean bag, area rug",
    "Educational Props": "procedural chalkboard on the wall, globe and books",
    "Minimalist & Clutter-Free": "no decor items"}
OPS[("bathroom", "decoration_and_accessories")] = {
    "Potted Plants & Natural Elements": "potted plants on the floor and on the vanity, a basket",
    "Art Gallery Wall": "four small framed pictures in a 2 x 2 grid above the toilet",
    "Woven Textiles & Rugs": "bath mat (JEV rug design) and woven baskets",
    "Minimalist Ceramic Vessels": "three ceramic vases on the vanity and shelves",
    "No Clutter / Bare": "no decor items"}
OPS[("kitchen", "decor_level")] = {
    "Minimalist Clean": "no items on the counters",
    "Functional Lived-In": "cookware, small appliances, a coffee machine and tableware on the counters",
    "Curated Artistic": "vases and a sculpture on the counters; two artworks",
    "Botanical Fresh": "potted plants on the counters and the floor",
    "Eclectic Maximalist": "fourteen mixed items (plants, tableware, vases, cookware, books) and three artworks"}


RM.BUILDERS.update({"bathroom": bathroom, "kitchen": kitchen, "children_room": children_room, "gallery": gallery,
                    "library": library, "waiting_room": waiting_room})
