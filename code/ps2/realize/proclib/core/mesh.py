from __future__ import annotations

import hashlib
import math
from contextlib import contextmanager
from dataclasses import dataclass, field

import numpy as np

TAU = 2.0 * math.pi
ROUND_M = 1e-4


def T(x=0.0, y=0.0, z=0.0):
    M = np.eye(4)
    M[:3, 3] = (x, y, z)
    return M


def Rz(a):
    c, s = math.cos(a), math.sin(a)
    M = np.eye(4)
    M[:2, :2] = [[c, -s], [s, c]]
    return M


def Rx(a):
    c, s = math.cos(a), math.sin(a)
    M = np.eye(4)
    M[1:3, 1:3] = [[c, -s], [s, c]]
    return M


def Ry(a):
    c, s = math.cos(a), math.sin(a)
    M = np.eye(4)
    M[0, 0], M[0, 2], M[2, 0], M[2, 2] = c, s, -s, c
    return M


def S(x, y=None, z=None):
    M = np.eye(4)
    M[0, 0], M[1, 1], M[2, 2] = x, x if y is None else y, x if z is None else z
    return M


@dataclass
class MeshData:
    V: np.ndarray
    idx: np.ndarray
    sizes: np.ndarray
    uv: np.ndarray
    role: np.ndarray
    roles: list
    part: np.ndarray
    parts: list
    smooth: np.ndarray
    meta: dict = field(default_factory=dict)

    @property
    def n_faces(self) -> int:
        return int(len(self.sizes))

    @property
    def n_tris(self) -> int:
        return int(np.sum(self.sizes - 2)) if len(self.sizes) else 0

    def starts(self) -> np.ndarray:
        return np.concatenate([[0], np.cumsum(self.sizes)[:-1]]).astype(np.int64) if len(self.sizes) else \
            np.zeros(0, np.int64)

    def tris(self):
        st = self.starts()
        out, src = [], []
        for n in np.unique(self.sizes):
            fi = np.nonzero(self.sizes == n)[0]
            if not len(fi):
                continue
            base = st[fi]
            for j in range(1, n - 1):
                out.append(np.stack([self.idx[base], self.idx[base + j], self.idx[base + j + 1]], 1))
                src.append(fi)
        if not out:
            return np.zeros((0, 3), np.int64), np.zeros(0, np.int64)
        return np.concatenate(out), np.concatenate(src)

    def bbox(self):
        if not len(self.V):
            return np.zeros(3), np.zeros(3)
        return self.V.min(0), self.V.max(0)

    def dims(self):
        lo, hi = self.bbox()
        return tuple(float(x) for x in (hi - lo))

    def recentred(self) -> "MeshData":
        lo, hi = self.bbox()
        sh = np.array([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
        return MeshData(self.V + sh, self.idx, self.sizes, self.uv, self.role, self.roles, self.part, self.parts,
                        self.smooth, dict(self.meta))

    def rounded(self) -> "MeshData":
        Vr = np.round(self.V / ROUND_M) * ROUND_M
        return MeshData(Vr, self.idx, self.sizes, self.uv, self.role, self.roles, self.part, self.parts,
                        self.smooth, dict(self.meta))

    def digest(self) -> str:
        h = hashlib.sha1()
        Vr = np.round(self.V / ROUND_M).astype(np.int64)
        for a in (Vr, self.idx.astype(np.int64), self.sizes.astype(np.int64),
                  np.round(self.uv / ROUND_M).astype(np.int64), self.role.astype(np.int64),
                  self.part.astype(np.int64), self.smooth.astype(np.int8)):
            h.update(np.ascontiguousarray(a).tobytes())
        h.update(repr((list(self.roles), list(self.parts))).encode())
        return h.hexdigest()

    def role_mask(self, role: str) -> np.ndarray:
        if role not in self.roles:
            return np.zeros(self.n_faces, bool)
        return self.role == self.roles.index(role)

    def part_mask(self, name: str) -> np.ndarray:
        if name not in self.parts:
            return np.zeros(self.n_faces, bool)
        return self.part == self.parts.index(name)

    def face_areas(self) -> np.ndarray:
        t, src = self.tris()
        a = 0.5 * np.linalg.norm(np.cross(self.V[t[:, 1]] - self.V[t[:, 0]], self.V[t[:, 2]] - self.V[t[:, 0]]), axis=1)
        out = np.zeros(self.n_faces)
        np.add.at(out, src, a)
        return out

    def face_normals(self) -> np.ndarray:
        st = self.starts()
        n = np.zeros((self.n_faces, 3))
        for k in np.unique(self.sizes):
            fi = np.nonzero(self.sizes == k)[0]
            P = self.V[self.idx[st[fi][:, None] + np.arange(k)[None]]]
            Q = np.roll(P, -1, axis=1)
            n[fi] = np.stack([((P[..., 1] - Q[..., 1]) * (P[..., 2] + Q[..., 2])).sum(1),
                              ((P[..., 2] - Q[..., 2]) * (P[..., 0] + Q[..., 0])).sum(1),
                              ((P[..., 0] - Q[..., 0]) * (P[..., 1] + Q[..., 1])).sum(1)], 1)
        ln = np.linalg.norm(n, axis=1, keepdims=True)
        return n / np.maximum(ln, 1e-12)

    def to_dict(self) -> dict:
        return {"V": self.V.tolist(), "idx": self.idx.tolist(), "sizes": self.sizes.tolist(), "uv": self.uv.tolist(),
                "role": self.role.tolist(), "roles": list(self.roles), "part": self.part.tolist(),
                "parts": list(self.parts), "smooth": self.smooth.astype(int).tolist(), "meta": self.meta}

    @staticmethod
    def merge(items) -> "MeshData":
        mb = MeshBuilder()
        for md in items:
            mb.add_mesh(md)
        return mb.build()


class MeshBuilder:

    def __init__(self):
        self._V, self._idx, self._sizes, self._uv = [], [], [], []
        self._role, self._part, self._smooth = [], [], []
        self.roles, self.parts = [], []
        self.nv = 0
        self.M = np.eye(4)
        self.cur_part = "body"
        self._auto = 0


    def _rid(self, role):
        if role not in self.roles:
            self.roles.append(role)
        return self.roles.index(role)

    def _pid(self, part):
        if part not in self.parts:
            self.parts.append(part)
        return self.parts.index(part)

    @contextmanager
    def at(self, M):
        old = self.M
        self.M = old @ M
        try:
            yield self
        finally:
            self.M = old

    @contextmanager
    def in_part(self, name):
        old = self.cur_part
        self.cur_part = name
        try:
            yield self
        finally:
            self.cur_part = old

    def new_part(self, prefix="p") -> str:
        self._auto += 1
        return f"{prefix}{self._auto}"


    def emit(self, V, faces, role, smooth=False, uv=None, part=None):
        V = np.asarray(V, float).reshape(-1, 3)
        R, t = self.M[:3, :3], self.M[:3, 3]
        Vw = V @ R.T + t
        if isinstance(faces, np.ndarray) and faces.ndim == 2:
            sizes = np.full(len(faces), faces.shape[1], np.int64)
            idx = faces.reshape(-1).astype(np.int64)
        else:
            sizes = np.array([len(f) for f in faces], np.int64)
            idx = np.array([i for f in faces for i in f], np.int64)
        m = len(sizes)
        if m == 0:
            return
        if uv is not None:
            uv = np.asarray(uv, float).reshape(-1, 2)
        if np.linalg.det(R) < 0:
            st = np.concatenate([[0], np.cumsum(sizes)[:-1]])
            perm = np.concatenate([s + np.arange(n)[::-1] for s, n in zip(st, sizes)])
            idx = idx[perm]
            if uv is not None:
                uv = uv[perm]
        if uv is None:
            uv = auto_uv(Vw, idx, sizes)
        self._V.append(Vw)
        self._idx.append(idx + self.nv)
        self.nv += len(Vw)
        self._sizes.append(sizes)
        self._uv.append(uv)
        self._role.append(np.full(m, self._rid(role), np.int64))
        self._part.append(np.full(m, self._pid(part or self.cur_part), np.int64))
        self._smooth.append(np.full(m, bool(smooth)))

    def add_mesh(self, md: MeshData, M=None):
        with self.at(M if M is not None else np.eye(4)):
            R, t = self.M[:3, :3], self.M[:3, 3]
            self._V.append(md.V @ R.T + t)
            self._idx.append(md.idx + self.nv)
            self.nv += len(md.V)
            self._sizes.append(md.sizes)
            self._uv.append(md.uv)
            self._role.append(np.array([self._rid(md.roles[r]) for r in md.role], np.int64))
            self._part.append(np.array([self._pid(md.parts[p]) for p in md.part], np.int64))
            self._smooth.append(md.smooth)

    def build(self, recentre=True) -> MeshData:
        if not self._V:
            z = np.zeros(0, np.int64)
            return MeshData(np.zeros((0, 3)), z, z, np.zeros((0, 2)), z, [], z, [], np.zeros(0, bool))
        md = MeshData(np.concatenate(self._V), np.concatenate(self._idx), np.concatenate(self._sizes),
                      np.concatenate(self._uv), np.concatenate(self._role), list(self.roles),
                      np.concatenate(self._part), list(self.parts), np.concatenate(self._smooth))
        return md.recentred() if recentre else md


    def quad(self, p0, p1, p2, p3, role, **kw):
        self.emit([p0, p1, p2, p3], [[0, 1, 2, 3]], role, **kw)

    def box(self, lo, hi, role, chamfer=0.0, **kw):
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        c, a = (lo + hi) / 2, np.abs(hi - lo) / 2
        r = min(chamfer, 0.45 * float(a.min())) if chamfer > 0 else 0.0
        if r <= 1e-5:
            self.emit(c + _BOX_SIGN * a, _BOX_FACES, role, **kw)
            return
        i = np.maximum(a - r, 1e-6)
        self.emit(c + _CB_SIGN * (_CB_FULL * a + (1 - _CB_FULL) * i), _CB_FACES, role, **kw)

    def cbox(self, center, size, role, chamfer=0.0, **kw):
        c, s = np.asarray(center, float), np.asarray(size, float) / 2
        self.box(c - s, c + s, role, chamfer, **kw)

    def rbox(self, center, size, role, r=0.04, seg=3, crown=0.0, smooth=True, uv=None, **kw):
        c, s = np.asarray(center, float), np.asarray(size, float)
        a = s / 2
        r = float(max(0.0, min(r, 0.49 * float(a.min()))))
        a_body = a.copy()
        if crown > 0:
            a_body[2] = a[2] - crown / 2
        V, F, U = rounded_box_mesh(a_body, r, seg, inner_div=6 if crown > 0 else 1)
        if crown > 0:
            top = V[:, 2] > a_body[2] - r - 1e-9
            f = np.clip(1 - (V[:, 0] / a_body[0]) ** 2, 0, 1) * np.clip(1 - (V[:, 1] / a_body[1]) ** 2, 0, 1)
            V[:, 2] = V[:, 2] + np.where(top, crown * f, 0.0)
            V[:, 2] -= crown / 2
        self.emit(V + c, F, role, smooth=smooth, uv=_uv_override(U, uv), **kw)


    def loft(self, rings, role, closed=True, caps=True, smooth=True, cap_role=None, **kw):
        rings = [np.asarray(r, float) for r in rings]
        k, n = len(rings), len(rings[0])
        V = np.concatenate(rings)
        faces, uvs = [], []
        seg_len = np.array([np.linalg.norm(rings[i + 1].mean(0) - rings[i].mean(0)) for i in range(k - 1)])
        vpos = np.concatenate([[0.0], np.cumsum(seg_len)])
        upos = [np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(np.vstack([r, r[:1]]) if closed else r,
                                                                         axis=0), axis=1))]) for r in rings]
        m = n if closed else n - 1
        for i in range(k - 1):
            for j in range(m):
                j1 = (j + 1) % n
                faces.append([i * n + j, i * n + j1, (i + 1) * n + j1, (i + 1) * n + j])
                uvs.extend([(upos[i][j], vpos[i]), (upos[i][j + 1], vpos[i]),
                            (upos[i + 1][j + 1], vpos[i + 1]), (upos[i + 1][j], vpos[i + 1])])
        self.emit(V, faces, role, smooth=smooth, uv=np.array(uvs), **kw)
        if caps and closed:
            for ring, flip in ((rings[0], True), (rings[-1], False)):
                pts = ring[::-1] if flip else ring
                self.emit(pts, [list(range(n))], cap_role or role, smooth=False, **kw)

    def sweep(self, path, profile, role, scale=None, closed=True, caps=True, smooth=True, up=(0, 0, 1), **kw):
        path = np.asarray(path, float)
        prof = np.asarray(profile, float)
        k = len(path)
        sc = np.ones((k, 2)) if scale is None else np.broadcast_to(
            np.asarray(scale, float).reshape(k if np.ndim(scale) else 1, -1), (k, 2)).astype(float)
        frames = path_frames(path, up)
        rings = [path[i] + (prof[:, 0:1] * sc[i, 0]) * frames[i][0] + (prof[:, 1:2] * sc[i, 1]) * frames[i][1]
                 for i in range(k)]
        self.loft(rings, role, closed=closed, caps=caps, smooth=smooth, **kw)

    def tube(self, p0, p1, r0, r1=None, role="metal", segs=16, caps=True, smooth=True, **kw):
        r1 = r0 if r1 is None else r1
        self.sweep([p0, p1], circle(segs), role, scale=[[r0, r0], [r1, r1]], caps=caps, smooth=smooth, **kw)

    def cyl(self, center_bottom, r, h, role, segs=24, r_top=None, **kw):
        c = np.asarray(center_bottom, float)
        self.tube(c, c + [0, 0, h], r, r_top, role, segs, **kw)

    def lathe(self, prof, role, segs=24, smooth=True, a0=0.0, a1=TAU, uv=None, **kw):
        prof = np.asarray(prof, float)
        k = len(prof)
        full = abs(a1 - a0 - TAU) < 1e-9
        ns = segs if full else segs + 1
        a = a0 + np.arange(ns) * (a1 - a0) / segs
        ca, sa = np.cos(a), np.sin(a)
        V = np.stack([prof[:, 0:1] * ca[None], prof[:, 0:1] * sa[None], np.repeat(prof[:, 1:2], ns, 1)], -1)
        faces, uvs = [], []
        plen = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
        rm = max(float(prof[:, 0].max()), 1e-3)
        step = (a1 - a0) / segs * rm
        for i in range(k - 1):
            for j in range(segs):
                j1 = (j + 1) % ns
                q = [i * ns + j, i * ns + j1, (i + 1) * ns + j1, (i + 1) * ns + j]
                quv = [(j * step, plen[i]), ((j + 1) * step, plen[i]), ((j + 1) * step, plen[i + 1]),
                       (j * step, plen[i + 1])]
                if prof[i, 0] < 1e-7:
                    q, quv = [q[0], q[2], q[3]], [quv[0], quv[2], quv[3]]
                elif prof[i + 1, 0] < 1e-7:
                    q, quv = q[:3], quv[:3]
                faces.append(q)
                uvs.extend(quv)
        self.emit(V.reshape(-1, 3), faces, role, smooth=smooth, uv=_uv_override(np.array(uvs), uv), **kw)

    def prism(self, pts, z0, z1, role, cap_role=None, caps=True, smooth=False, **kw):
        pts = ccw(np.asarray(pts, float))
        n = len(pts)
        ring0 = np.c_[pts, np.full(n, z0)]
        ring1 = np.c_[pts, np.full(n, z1)]
        self.loft([ring0, ring1], role, closed=True, caps=False, smooth=smooth, **kw)
        if caps:
            tri = earcut(pts)
            self.emit(ring1, tri, cap_role or role, **kw)
            self.emit(ring0, [t[::-1] for t in tri], cap_role or role, **kw)

    def sheet(self, pts2d, z0, z1, thickness, role, smooth=True, **kw):
        p = np.asarray(pts2d, float)
        n = len(p)
        if n < 2:
            return
        d = np.gradient(p, axis=0)
        nrm = np.c_[-d[:, 1], d[:, 0]]
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
        nrm *= np.where(nrm[:, 1:2] < 0, -1.0, 1.0)
        q = p + thickness * nrm
        loop = np.vstack([p, q[::-1]])
        if np.sum(loop[:, 0] * np.roll(loop[:, 1], -1) - np.roll(loop[:, 0], -1) * loop[:, 1]) < 0:
            loop = loop[::-1].copy()
        m = len(loop)
        ring0, ring1 = np.c_[loop, np.full(m, z0)], np.c_[loop, np.full(m, z1)]
        self.loft([ring0, ring1], role, closed=True, caps=False, smooth=smooth, **kw)

        top = [[i, i + 1, m - 2 - i, m - 1 - i] for i in range(n - 1)]
        self.emit(ring1, top, role, **kw)
        self.emit(ring0, [f[::-1] for f in top], role, **kw)


def _uv_override(U, uv):
    if uv is None:
        return U
    a = np.asarray(uv, float)
    if a.shape == (2,):
        return np.tile(a, (len(U), 1))
    a = a.reshape(-1, 2)
    if len(a) != len(U):
        raise ValueError(f"uv override has {len(a)} corners, the primitive has {len(U)}")
    return a


def circle(n, r=1.0, phase=0.0):
    a = phase + np.arange(n) * TAU / n
    return np.c_[r * np.cos(a), r * np.sin(a)]


def rounded_rect(w, h, r, n=4):
    r = max(0.0, min(r, w / 2 - 1e-6, h / 2 - 1e-6))
    if r <= 1e-6:
        return np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])
    pts = []
    for cx, cy, a0 in ((w / 2 - r, -h / 2 + r, -math.pi / 2), (w / 2 - r, h / 2 - r, 0.0),
                       (-w / 2 + r, h / 2 - r, math.pi / 2), (-w / 2 + r, -h / 2 + r, math.pi)):
        for i in range(n + 1):
            a = a0 + i * (math.pi / 2) / n
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return np.array(pts)


def ccw(pts):
    x, y = pts[:, 0], pts[:, 1]
    area = 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
    return pts if area >= 0 else pts[::-1].copy()


def earcut(pts):
    idx = list(range(len(pts)))
    tris = []

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        found = False
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if cross(a, b, c) <= 1e-14:
                continue
            ok = True
            for j in idx:
                if j in (i0, i1, i2):
                    continue
                p = pts[j]
                if cross(a, b, p) >= 0 and cross(b, c, p) >= 0 and cross(c, a, p) >= 0:
                    ok = False
                    break
            if ok:
                tris.append([i0, i1, i2])
                idx.pop(k)
                found = True
                break
        if not found:
            break
    if len(idx) == 3:
        tris.append(idx[:])
    return tris


def path_frames(path, up=(0, 0, 1)):
    path = np.asarray(path, float)
    k = len(path)
    tang = np.gradient(path, axis=0) if k > 2 else np.repeat((path[1:] - path[:1]), k, 0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-12)
    up = np.asarray(up, float)
    u = np.cross(tang[0], up)
    if np.linalg.norm(u) < 1e-6:
        u = np.cross(tang[0], [1.0, 0.0, 0.0])
    u /= np.linalg.norm(u)
    out = []
    for i in range(k):
        if i > 0:
            u = u - np.dot(u, tang[i]) * tang[i]
            u /= max(np.linalg.norm(u), 1e-12)
        v = np.cross(tang[i], u)
        out.append((u, v))
    return out


def auto_uv(Vw, idx, sizes):
    st = np.concatenate([[0], np.cumsum(sizes)[:-1]])
    p0, p1, p2 = Vw[idx[st]], Vw[idx[st + 1]], Vw[idx[st + 2]]
    n = np.abs(np.cross(p1 - p0, p2 - p0))
    ax = np.repeat(np.argmax(n, 1), sizes)
    P = Vw[idx]
    u = np.where(ax == 0, P[:, 1], P[:, 0])
    v = np.where(ax == 2, P[:, 1], P[:, 2])
    return np.stack([u, v], 1)


def _cbox_topology():
    import itertools
    keys = [(ax, s) for ax in range(3) for s in itertools.product((-1, 1), repeat=3)]
    U = np.array([[s[c] * (1.0 if c == ax else 0.6) for c in range(3)] for ax, s in keys])
    faces = []

    def add(ids, n):
        c = U[ids].mean(0)
        n = np.asarray(n, float) / np.linalg.norm(n)
        t1 = np.cross(n, [0.31, 0.53, 0.79])
        t1 /= np.linalg.norm(t1)
        t2 = np.cross(n, t1)
        ang = [math.atan2(np.dot(U[j] - c, t2), np.dot(U[j] - c, t1)) for j in ids]
        faces.append([ids[o] for o in np.argsort(ang)])

    for ax in range(3):
        for s in (-1, 1):
            n = [0, 0, 0]
            n[ax] = s
            add([j for j, (a, ss) in enumerate(keys) if a == ax and ss[ax] == s], n)
    for a1, a2 in ((0, 1), (0, 2), (1, 2)):
        for s1 in (-1, 1):
            for s2 in (-1, 1):
                n = [0, 0, 0]
                n[a1], n[a2] = s1, s2
                add([j for j, (a, ss) in enumerate(keys) if a in (a1, a2) and ss[a1] == s1 and ss[a2] == s2], n)
    for s in itertools.product((-1, 1), repeat=3):
        add([j for j, (a, ss) in enumerate(keys) if ss == s], s)
    full = np.array([[1.0 if c == ax else 0.0 for c in range(3)] for ax, s in keys])
    sign = np.array([s for ax, s in keys], float)
    return full, sign, faces


_CB_FULL, _CB_SIGN, _CB_FACES = _cbox_topology()
_BOX_FACES = np.array([[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]])[:, ::-1]
_BOX_SIGN = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], float)


def _axis_grid(a, r, seg, inner_div=1):
    inner = np.linspace(-(a - r), a - r, inner_div + 1) if a - r > 1e-9 else np.array([0.0])
    if r <= 1e-9:
        return np.unique(np.round(np.concatenate([[-a, a], inner]), 12))
    ring = (a - r) + r * np.sin(np.linspace(0, math.pi / 2, seg + 1))[1:]
    return np.unique(np.round(np.concatenate([-ring[::-1], inner, ring]), 12))


def rounded_box_mesh(a, r, seg, inner_div=1):
    gx, gy, gz = (_axis_grid(a[i], r, seg, inner_div) for i in range(3))
    V, F, U = [], [], []
    vid = {}

    def vert(p):
        inner = np.clip(p, -(a - r), a - r)
        d = p - inner
        ln = np.linalg.norm(d)
        q = inner + (d / ln * r if ln > 1e-12 and r > 0 else d)
        key = tuple(np.round(q, 9))
        if key not in vid:
            vid[key] = len(V)
            V.append(q)
        return vid[key]

    for ax in range(3):
        o1, o2 = [i for i in range(3) if i != ax]
        g1, g2 = (gx, gy, gz)[o1], (gx, gy, gz)[o2]
        for s in (-1, 1):
            ids = np.empty((len(g1), len(g2)), int)
            for i, u in enumerate(g1):
                for j, v in enumerate(g2):
                    p = np.zeros(3)
                    p[ax], p[o1], p[o2] = s * a[ax], u, v
                    ids[i, j] = vert(p)
            for i in range(len(g1) - 1):
                for j in range(len(g2) - 1):
                    q = [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]]

                    cyc = (o1 - ax) % 3 == 1
                    if (s > 0) != cyc:
                        q = q[::-1]
                    if len(set(q)) < 3:
                        continue
                    q = list(dict.fromkeys(q))
                    F.append(q)
    V = np.array(V)
    idx = [i for f in F for i in f]
    sizes = [len(f) for f in F]
    U = auto_uv(V, np.array(idx), np.array(sizes))
    return V, F, U
