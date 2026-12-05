from __future__ import annotations

import fnmatch
import time

import numpy as np

from .mesh import MeshData

TOL_DIMS = 0.005
TOL_FLOOR = 0.001
TOL_CONTACT = 0.001
TOL_PEN = 0.003
TOL_BACK = 0.002
CORE_TIME_S = 0.5
BUDGET = {"seating": 80000, "beds": 80000, "chairs": 40000, "tables": 40000, "storage": 40000, "shelving": 80000,
          "window": 40000, "lamps": 20000, "panelling": 60000, "rugs": 20000, "art": 20000, "fixtures": 40000,
          "placeholder": 100}
_CHUNK = 2_000_000


def pt_tri_dist(P, A, B, C):
    P = P[:, None, :]
    A, B, C = A[None], B[None], C[None]
    ab, ac, ap = B - A, C - A, P - A
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp = P - B
    d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    cp = P - C
    d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va = d3 * d6 - d5 * d4
    vb = d5 * d2 - d1 * d6
    vc = d1 * d4 - d3 * d2
    den = np.where(np.abs(va + vb + vc) < 1e-30, 1e-30, va + vb + vc)
    v = vb / den
    w = vc / den
    Q = A + ab * v[..., None] + ac * w[..., None]

    with np.errstate(divide="ignore", invalid="ignore"):
        t_ab = np.clip(d1 / np.where(d1 - d3 == 0, 1e-30, d1 - d3), 0, 1)
        t_ac = np.clip(d2 / np.where(d2 - d6 == 0, 1e-30, d2 - d6), 0, 1)
        t_bc = np.clip((d4 - d3) / np.where((d4 - d3) + (d5 - d6) == 0, 1e-30, (d4 - d3) + (d5 - d6)), 0, 1)
    E_ab = A + ab * t_ab[..., None]
    E_ac = A + ac * t_ac[..., None]
    E_bc = B + (C - B) * t_bc[..., None]
    reg_a = (d1 <= 0) & (d2 <= 0)
    reg_b = (d3 >= 0) & (d4 <= d3)
    reg_c = (d6 >= 0) & (d5 <= d6)
    reg_ab = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    reg_ac = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    reg_bc = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
    Q = np.where(reg_bc[..., None], E_bc, Q)
    Q = np.where(reg_ac[..., None], E_ac, Q)
    Q = np.where(reg_ab[..., None], E_ab, Q)
    Q = np.where(reg_c[..., None], np.broadcast_to(C, Q.shape), Q)
    Q = np.where(reg_b[..., None], np.broadcast_to(B, Q.shape), Q)
    Q = np.where(reg_a[..., None], np.broadcast_to(A, Q.shape), Q)
    return np.linalg.norm(P - Q, axis=-1)


def min_dist(P, V, T):
    if not len(P) or not len(T):
        return np.full(len(P), np.inf)
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    out = np.full(len(P), np.inf)
    step = max(1, _CHUNK // max(1, len(T)))
    for i in range(0, len(P), step):
        out[i:i + step] = pt_tri_dist(P[i:i + step], A, B, C).min(1)
    return out


def winding(P, V, T):
    if not len(P) or not len(T):
        return np.zeros(len(P))
    out = np.zeros(len(P))
    step = max(1, _CHUNK // max(1, len(T)))
    for i in range(0, len(P), step):
        p = P[i:i + step, None, :]
        a, b, c = V[T[:, 0]][None] - p, V[T[:, 1]][None] - p, V[T[:, 2]][None] - p
        la, lb, lc = (np.linalg.norm(x, axis=-1) for x in (a, b, c))
        num = (a * np.cross(b, c)).sum(-1)
        den = la * lb * lc + (a * b).sum(-1) * lc + (a * c).sum(-1) * lb + (b * c).sum(-1) * la
        out[i:i + step] = (2 * np.arctan2(num, den)).sum(1) / (4 * np.pi)
    return out


def _weld(V, tol=1e-6):
    key = np.round(V / tol).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    return inv.reshape(-1)


def is_closed(V, T) -> bool:
    if not len(T):
        return False
    w = _weld(V)
    Tw = w[T]
    e = np.sort(np.concatenate([Tw[:, [0, 1]], Tw[:, [1, 2]], Tw[:, [2, 0]]]), axis=1)
    e = e[e[:, 0] != e[:, 1]]
    _, cnt = np.unique(e, axis=0, return_counts=True)
    return bool(len(cnt)) and bool(np.all(cnt % 2 == 0))


class _Parts:

    def __init__(self, md: MeshData):
        self.md = md
        self.T, src = md.tris()
        self.tpart = md.part[src] if len(src) else np.zeros(0, np.int64)
        self.names = list(md.parts)
        self.cache = {}

    def get(self, i):
        if i not in self.cache:
            T = self.T[self.tpart == i]
            V = self.md.V
            used = np.unique(T)
            tri = V[T]
            cen = tri.mean(1) if len(T) else np.zeros((0, 3))
            mids = ((tri + np.roll(tri, -1, axis=1)) / 2).reshape(-1, 3) if len(T) else np.zeros((0, 3))
            S = np.unique(np.round(np.concatenate([V[used], cen, mids]), 7), axis=0) if len(T) else np.zeros((0, 3))
            lo = V[used].min(0) if len(used) else np.zeros(3)
            hi = V[used].max(0) if len(used) else np.zeros(3)
            self.cache[i] = (T, S, lo, hi)
        return self.cache[i]

    def dist(self, i, j, tol):
        Ti, Si, loi, hii = self.get(i)
        Tj, Sj, loj, hij = self.get(j)
        gap = np.maximum(0, np.maximum(loi - hij, loj - hii)).max()
        if gap > tol:
            return float(gap)
        V = self.md.V
        a = Si[np.all((Si >= loj - tol) & (Si <= hij + tol), 1)]
        b = Sj[np.all((Sj >= loi - tol) & (Sj <= hii + tol), 1)]
        d = np.inf
        if len(a):
            d = min(d, float(min_dist(a, V, Tj).min()))
        if len(b) and d > tol:
            d = min(d, float(min_dist(b, V, Ti).min()))
        return d


def _match(name, pats):
    return any(fnmatch.fnmatch(name, p) for p in pats)


def _pair_allowed(a, b, allowed):
    for pa, pb in allowed:
        if (fnmatch.fnmatch(a, pa) and fnmatch.fnmatch(b, pb)) or (fnmatch.fnmatch(a, pb) and fnmatch.fnmatch(b, pa)):
            return True
    return False


def check_dims(md: MeshData, dims, tol=TOL_DIMS) -> list:
    if not len(md.V):
        return ["empty mesh (0 vertices)"]
    lo, hi = md.bbox()
    size = hi - lo
    errs = [f"axis {'xyz'[k]}: bbox {size[k]:.4f} vs dims {dims[k]:.4f}" for k in range(3)
            if abs(size[k] - dims[k]) > tol]
    c = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]
    if max(abs(x) for x in c) > 0.001:
        errs.append(f"origin not at bottom centre: {np.round(c, 4).tolist()}")
    return errs


def check_floor(md: MeshData, tol=TOL_FLOOR, min_points=3, full_base_frac=0.25, cluster=0.02, stable=True) -> list:
    V = md.V
    if not len(V):
        return ["empty mesh"]
    if abs(V[:, 2].min()) > tol:
        return [f"lowest vertex at z = {V[:, 2].min():.4f}"]
    C = V[np.abs(V[:, 2]) <= tol][:, :2]
    lo, hi = md.bbox()
    foot = max(1e-9, (hi[0] - lo[0]) * (hi[1] - lo[1]))
    cells = np.unique(np.floor(C / cluster).astype(np.int64), axis=0)
    n_clusters = _n_components_grid(cells)
    hull = _hull(C)
    area = _poly_area(hull) if len(hull) >= 3 else 0.0
    errs = []
    if n_clusters < min_points and area < full_base_frac * foot:
        errs.append(f"{n_clusters} support clusters, contact hull {area:.4f} m2 < {full_base_frac} x footprint")
    if stable and len(hull) >= 3 and not _in_poly(np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2]), hull):
        errs.append("footprint centre outside the support polygon")
    if stable and len(hull) < 3:
        errs.append("support polygon degenerate (< 3 hull points)")
    return errs


def check_floating(md: MeshData, anchor="floor", exempt=(), tol=TOL_CONTACT, dims=None) -> list:
    P = _Parts(md)
    n = len(P.names)
    lo, hi = md.bbox()
    anchors = (anchor,) if isinstance(anchor, str) else tuple(anchor)
    root = set()
    for i in range(n):
        T, S, plo, phi = P.get(i)
        if not len(T):
            continue
        if ("floor" in anchors and plo[2] <= lo[2] + tol) or ("wall" in anchors and phi[1] >= hi[1] - tol) or \
                ("ceiling" in anchors and phi[2] >= hi[2] - tol):
            root.add(i)
    adj = {i: set() for i in range(n)}
    for i in range(n):
        for j in range(i + 1, n):
            if P.dist(i, j, tol) <= tol:
                adj[i].add(j)
                adj[j].add(i)
    seen, stack = set(root), list(root)
    while stack:
        k = stack.pop()
        for m in adj[k]:
            if m not in seen:
                seen.add(m)
                stack.append(m)
    errs = []
    for i, nm in enumerate(P.names):
        if i in seen or _match(nm, exempt) or not len(P.get(i)[0]):
            continue
        near = min((P.dist(i, j, 1.0) for j in range(n) if j != i), default=np.inf)
        errs.append(f"part {nm!r} floats (nearest other part {near * 1000:.1f} mm; anchor {anchors})")
    return errs


def pieces(md: MeshData):
    nf = md.n_faces
    if not nf:
        return np.zeros(0, np.int64), []
    w = _weld(md.V)
    st = md.starts()
    parent = np.arange(nf)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    first = {}
    for f in range(nf):
        for v in w[md.idx[st[f]:st[f] + md.sizes[f]]]:
            key = (int(md.part[f]), int(v))
            g = first.setdefault(key, f)
            if g != f:
                ra, rb = find(f), find(g)
                if ra != rb:
                    parent[max(ra, rb)] = min(ra, rb)
    roots = np.array([find(f) for f in range(nf)])
    uniq, comp = np.unique(roots, return_inverse=True)
    names, cnt = [], {}
    for r in uniq:
        pn = md.parts[int(md.part[r])] if len(md.parts) else "body"
        cnt[pn] = cnt.get(pn, 0) + 1
        names.append((pn, cnt[pn]))
    return comp.astype(np.int64), names


def check_floating_pieces(md: MeshData, anchor="floor", exempt=(), tol=TOL_CONTACT, embed=True) -> list:
    comp, names = pieces(md)
    n = len(names)
    if n == 0:
        return []
    T, src = md.tris()
    tcomp = comp[src] if len(src) else np.zeros(0, np.int64)
    V = md.V
    info = []
    for i in range(n):
        Ti = T[tcomp == i]
        tri = V[Ti]
        S = np.unique(np.round(np.concatenate([V[np.unique(Ti)], tri.mean(1),
                                               ((tri + np.roll(tri, -1, axis=1)) / 2).reshape(-1, 3)]), 7), axis=0)
        info.append((Ti, S, V[np.unique(Ti)].min(0), V[np.unique(Ti)].max(0), is_closed(V, Ti) if embed else False))
    lo, hi = md.bbox()
    anchors = (anchor,) if isinstance(anchor, str) else tuple(anchor)
    LO = np.array([x[2] for x in info])
    HI = np.array([x[3] for x in info])
    root = set(np.nonzero((("floor" in anchors) & (LO[:, 2] <= lo[2] + tol)) |
                          (("wall" in anchors) & (HI[:, 1] >= hi[1] - tol)) |
                          (("ceiling" in anchors) & (HI[:, 2] >= hi[2] - tol)))[0].tolist())
    near = np.all((LO[:, None, :] <= HI[None, :, :] + tol) & (LO[None, :, :] <= HI[:, None, :] + tol), -1)

    def touch(i, j):
        Ti, Si, loi, hii, ci = info[i]
        Tj, Sj, loj, hij, cj = info[j]
        a = Si[np.all((Si >= loj - tol) & (Si <= hij + tol), 1)]
        b = Sj[np.all((Sj >= loi - tol) & (Sj <= hii + tol), 1)]
        if len(a) and float(min_dist(a, V, Tj).min()) <= tol:
            return True
        if len(b) and float(min_dist(b, V, Ti).min()) <= tol:
            return True
        if embed and cj and len(a) and np.any(np.abs(winding(a, V, Tj)) > 0.5):
            return True
        if embed and ci and len(b) and np.any(np.abs(winding(b, V, Ti)) > 0.5):
            return True
        return False
    adj = {i: set() for i in range(n)}
    for i in range(n):
        for j in np.nonzero(near[i, i + 1:])[0] + i + 1:
            if touch(i, int(j)):
                adj[i].add(int(j))
                adj[int(j)].add(i)
    seen, stack = set(root), list(root)
    while stack:
        k = stack.pop()
        for m in adj[k]:
            if m not in seen:
                seen.add(m)
                stack.append(m)
    errs = []
    for i, (pn, k) in enumerate(names):
        if i in seen or _match(pn, exempt):
            continue
        errs.append(f"piece {pn!r}#{k} floats (not connected to {anchors} through touching or embedded pieces)")
    return errs


def anchor_area(md: MeshData, anchor="wall", tol=0.001, min_normal=0.95, parts=None) -> float:
    if not md.n_faces:
        return 0.0
    lo, hi = md.bbox()
    ax, val, sgn = {"wall": (1, hi[1], 1.0), "ceiling": (2, hi[2], 1.0), "floor": (2, lo[2], -1.0)}[anchor]
    nrm = md.face_normals()
    A = md.face_areas()
    st = md.starts()
    ok = sgn * nrm[:, ax] >= min_normal
    if parts is not None:
        ids = [i for i, nm in enumerate(md.parts) if _match(nm, parts)]
        ok &= np.isin(md.part, ids)
    for f in np.nonzero(ok)[0]:
        v = md.V[md.idx[st[f]:st[f] + md.sizes[f]], ax]
        ok[f] = bool(np.all(np.abs(v - val) <= tol))
    return float(A[ok].sum())


def check_anchor_contact(md: MeshData, anchor, min_area, parts=None, tol=0.001, min_normal=0.95) -> list:
    a = anchor_area(md, anchor, tol=tol, min_normal=min_normal, parts=parts)
    return [] if a >= min_area else [f"{anchor} contact {a:.4f} m2 < {min_area} m2" +
                                     (f" (parts {list(parts)})" if parts else "")]


def check_mounts(md: MeshData, mounts, anchor="wall", tol=0.002, min_normal=0.9) -> list:
    errs = []
    for pat, need in mounts or ():
        if not any(fnmatch.fnmatch(nm, pat) for nm in md.parts):
            errs.append(f"no part matches mount pattern {pat!r}")
            continue
        a = anchor_area(md, anchor, tol=tol, min_normal=min_normal, parts=(pat,))
        if a < need:
            errs.append(f"mount {pat!r}: {a:.4f} m2 on the {anchor} plane < {need} m2")
    return errs


def check_penetration(md: MeshData, allowed=(), tol=TOL_PEN) -> list:
    P = _Parts(md)
    V = md.V
    n = len(P.names)
    errs = []
    closed = {}
    for j in range(n):
        Tj = P.get(j)[0]
        closed[j] = is_closed(V, Tj)
    for i in range(n):
        Ti, Si, loi, hii = P.get(i)
        for j in range(n):
            if i == j or not closed[j] or _pair_allowed(P.names[i], P.names[j], allowed):
                continue
            Tj, Sj, loj, hij = P.get(j)
            if np.any(loi > hij - tol) or np.any(loj > hii - tol):
                continue
            pts = Si[np.all((Si > loj + tol) & (Si < hij - tol), 1)]
            if not len(pts):
                continue
            inside = np.abs(winding(pts, V, Tj)) > 0.5
            if not inside.any():
                continue
            depth = min_dist(pts[inside], V, Tj)
            if depth.max() > tol:
                errs.append(f"part {P.names[i]!r} inside {P.names[j]!r} by {depth.max() * 1000:.1f} mm")
    return errs


def check_inside(md: MeshData, inner_pats, outer_box, tol=0.001) -> list:
    lo, hi = np.asarray(outer_box[0], float), np.asarray(outer_box[1], float)
    P = _Parts(md)
    errs = []
    for i, nm in enumerate(P.names):
        if not _match(nm, inner_pats):
            continue
        _, _, plo, phi = P.get(i)
        if np.any(plo < lo - tol) or np.any(phi > hi + tol):
            errs.append(f"part {nm!r} leaves the body box")
    return errs


def check_budget(md: MeshData, cat=None, max_tris=None) -> list:
    lim = max_tris if max_tris is not None else BUDGET.get(cat)
    if lim is None:
        return [f"no budget for category {cat!r}"]
    return [] if md.n_tris <= lim else [f"{md.n_tris} triangles > budget {lim}"]


def check_time(build_fn, limit=CORE_TIME_S, repeat=1) -> list:
    best = np.inf
    for _ in range(repeat):
        t0 = time.perf_counter()
        build_fn()
        best = min(best, time.perf_counter() - t0)
    return [] if best <= limit else [f"core build {best:.3f} s > {limit} s"]


def check_determinism(build_fn) -> list:
    a, b = build_fn(), build_fn()
    return [] if a.digest() == b.digest() else ["two builds differ (digest)"]


def check_roles(md: MeshData, mats: dict) -> list:
    from .materials import ROLES
    errs = []
    if len(md.role) != md.n_faces:
        errs.append("role array length != face count")
    for r in md.roles:
        if r not in ROLES:
            errs.append(f"role {r!r} not in core.materials.ROLES")
        if r not in mats:
            errs.append(f"role {r!r} has no material")
    return errs


def check_back_plane(md: MeshData, tol=TOL_BACK, min_frac=0.1) -> list:
    lo, hi = md.bbox()
    nrm = md.face_normals()
    area = md.face_areas()
    st = md.starts()
    ymin_face = np.array([md.V[md.idx[s:s + k], 1].min() for s, k in zip(st, md.sizes)]) if md.n_faces else \
        np.zeros(0)
    back = (nrm[:, 1] > 0.9) & (ymin_face >= hi[1] - tol)
    a = float(area[back].sum())
    need = min_frac * (hi[0] - lo[0]) * (hi[2] - lo[2])
    return [] if a >= need else [f"back plane area {a:.4f} m2 < {need:.4f} m2 at y = {hi[1]:.4f}"]


def light_power(md: MeshData, mats: dict, role="emit") -> float:
    m = md.role_mask(role)
    s = float((mats.get(role) or {}).get("emit") or 0.0)
    return float(md.face_areas()[m].sum()) * s


def check_light_power(md: MeshData, mats: dict, ref: float, rel=0.2) -> list:
    lp = light_power(md, mats)
    if ref <= 0:
        return [] if lp == 0 else [f"emits {lp:.4f} where the reference emits 0"]
    return [] if abs(lp / ref - 1) <= rel else [f"light power {lp:.4f} vs reference {ref:.4f} (> {rel:.0%})"]


def run_all(md: MeshData, dims, *, cat=None, mats=None, contact="floor", wall_backed=False, allowed=(),
            exempt=(), inner=None, max_tris=None, by_piece=False) -> dict:
    res = {"dims": check_dims(md, dims)}
    if contact in ("floor", "table"):
        res["floor"] = check_floor(md, stable=(contact == "floor"))
    anchor = {"floor": "floor", "table": "floor", "wall": "wall", "ceiling": "ceiling", "none": ("floor", "wall",
                                                                                                "ceiling")}[contact]
    if wall_backed and anchor == "floor":
        anchor = ("floor", "wall")
    res["floating"] = check_floating(md, anchor=anchor, exempt=exempt)
    if by_piece:
        res["floating_pieces"] = check_floating_pieces(md, anchor=anchor, exempt=exempt)
    res["penetration"] = check_penetration(md, allowed=allowed)
    if inner:
        res["inside"] = check_inside(md, inner[0], inner[1])
    res["budget"] = check_budget(md, cat, max_tris)
    if mats is not None:
        res["roles"] = check_roles(md, mats)
    if wall_backed:
        res["back_plane"] = check_back_plane(md)
    return res


def failed(res: dict) -> bool:
    return any(v for v in res.values())


def check_counts(before: dict, after: dict, replaced: dict | None = None) -> list:
    if replaced:
        before = dict(before)
        for c, k in replaced.items():
            before[c] = before.get(c, 0) + int(k)
    errs = []
    for c, n in before.items():
        m = after.get(c, 0)
        if n > 0 and m == 0:
            errs.append(f"{c}: {n} before, 0 after")
        elif m != n:
            errs.append(f"{c}: {n} before, {m} after")
    for c, m in after.items():
        if c not in before and m:
            errs.append(f"{c}: 0 before, {m} after")
    return errs


def _n_components_grid(cells):
    if not len(cells):
        return 0
    s = {tuple(c) for c in cells}
    seen, n = set(), 0
    for c in s:
        if c in seen:
            continue
        n += 1
        stack = [c]
        seen.add(c)
        while stack:
            x, y = stack.pop()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = (x + dx, y + dy)
                    if q in s and q not in seen:
                        seen.add(q)
                        stack.append(q)
    return n


def _hull(P):
    P = np.unique(np.round(np.asarray(P, float), 7), axis=0)
    if len(P) < 3:
        return P
    P = P[np.lexsort((P[:, 1], P[:, 0]))]

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in P:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in P[::-1]:
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return np.array(lower[:-1] + upper[:-1])


def _poly_area(H):
    x, y = H[:, 0], H[:, 1]
    return float(abs(0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)))


def _in_poly(p, H, eps=1e-9):
    n = len(H)
    for k in range(n):
        a, b = H[k], H[(k + 1) % n]
        if (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) < -eps:
            return False
    return True
