from __future__ import annotations

import colorsys
import re
import statistics
from functools import lru_cache

from . import core
from .open import procfurn as PF, questions as Q, spec as S

TAG = "ov2"
MAX_Q = Q.MAX_Q
VOICE_USER = "user_wants"
VOICES = (VOICE_USER,)
K_OBJ = 5
BACKENDS: dict = {}


def backends():
    r, m = BACKENDS.get("retrieve"), BACKENDS.get("materials")
    if r is None:
        from .open import retrieve as r
    if m is None:
        from .open import materials as m
    return r, m


def norm_hex(h) -> str | None:
    if not isinstance(h, str):
        return None
    s = h.strip().lstrip("#").lower()
    if re.fullmatch(r"[0-9a-f]{3}", s):
        s = "".join(c * 2 for c in s)
    return "#" + s if re.fullmatch(r"[0-9a-f]{6}", s) else None


def shade(h: str, dl: float) -> str:
    hh, ll, ss = colorsys.rgb_to_hls(*core.hex2rgb(h))
    r, g, b = colorsys.hls_to_rgb(hh, min(1.0, max(0.0, ll + dl)), ss)
    return "#" + "".join(f"{int(round(max(0.0, min(1.0, c)) * 255)):02x}" for c in (r, g, b))


def mat_text(mid) -> str:
    m = core.catalog()["mat_by_id"][mid]
    return f"{m['name']}; tags: {', '.join(t for t in m['tags'] if not t.isdigit())[:120]}; colour: {m['colour_desc']}"


@lru_cache(maxsize=1)
def type_stats() -> dict:
    by: dict = {}
    for a in core.catalog()["assets"]:
        if a.get("size_w_m") is None:
            continue
        by.setdefault(a["type"], []).append(a)
    out = {}
    for t, rows in by.items():
        pl = statistics.mode([r.get("placement") or "floor" for r in rows])
        out[t] = {"size_cm": [round(100 * statistics.median(r[k] for r in rows), 1)
                              for k in ("size_w_m", "size_d_m", "size_h_m")],
                  "surface": S.PLACEMENT_SURFACE.get(pl, "floor")}
    return out


def _surface(t: str, support: str | None) -> str:
    s = type_stats().get(t, {}).get("surface", "floor")
    return (support or "table") if s == "table" else s


def _size(t: str, size_bin: str | None) -> list | None:
    base = type_stats().get(t, {}).get("size_cm")
    if not base:
        return None
    f = S.SIZE_BINS.get(size_bin or "standard", 1.0)
    return [round(v * f, 1) for v in base]


FULL_SET = ("floor", "wall_finish")


def _surf(m, text, use, tint=None, cover="material", pattern=None, full=False) -> dict:
    hits = m.surfaces(text, None, k=1) if full else (m.surfaces(text, use, k=1) if use else [])
    return {"acg": hits[0]["acg"] if hits else None, "tint": tint, "cover": cover, "pattern": pattern}


def _objects(r, room, attr, cls, text, ch, rlog, types=None) -> list:
    out = []
    for t in (types or S.class_types(cls)):
        b = ch["count"].get(t)
        n = S.COUNT_VALUES.get(b, 0) if b else 0
        if n <= 0:
            continue
        q = f"{t.replace('_', ' ')}, {text}"
        size = _size(t, ch.get("size"))
        hits = r.objects(q, types=[t], size_cm=size, k=K_OBJ)
        uids = [h["uid"] for h in hits][:K_OBJ]
        rlog[t] = {"query": q, "uids": uids, "scores": [round(float(h.get("score", 0.0)), 4) for h in hits][:K_OBJ]}
        sf = _surface(t, ch.get("support"))
        if n >= 2 and ch.get("alike") == "mixed" and S.is_furniture(t) and len(uids) >= 2:


            out += [S.ObjectReq(type=t, count=1, query=q, uids=uids[i % len(uids):] + uids[:i % len(uids)],
                                surface=sf, size_cm=size) for i in range(n)]
            continue
        out.append(S.ObjectReq(type=t, count=n, query=q, uids=uids, surface=sf, size_cm=size))
    return out


def build_spec(room, attr, cand, ch, rank, r, m) -> tuple[dict, dict]:
    cls, fld = S.owner(room, attr)
    text = Q.cand_text(cand) if cand.get("voice") is None else ((cand.get("look") or "").strip() or cand["label"])
    hx = norm_hex(cand.get("hex"))
    col = hx or norm_hex(m.colour(text))
    s = S.ComponentSpec(attr=attr, cls=cls, field=fld, label=cand["label"].strip(), look=(cand.get("look") or "").strip(),
                        voice=cand.get("voice"))
    use = S.CLASSES[cls]["use"]
    rlog: dict = {}
    if cls == "paint":
        s.colours = {fld: col}
    elif cls == "wall_finish":
        cover = ch.get("cover", "material")
        pat = ch.get("pattern") if cover == "pattern" else None
        s.surfaces = {fld: _surf(m, text, use, None, cover, pat, full=True) if cover in ("material", "relief", "panels", "image")
                      else _surf(m, text, None, None, cover, pat)}
        s.colours = {fld: col}
    elif cls in ("floor", "counter"):
        if cls == "floor":
            cover = ch.get("floor_cover", "material")
            s.surfaces = {fld: _surf(m, text, use, None, cover, ch.get("pattern") if cover == "pattern" else None,
                                     full=True)}
        else:
            s.surfaces = {fld: _surf(m, text, use)}
        if hx:
            s.colours = {fld: hx}
        if cls == "floor" and ch.get("rug") == "yes":
            s.surfaces["rug"] = _surf(m, text, "rug", hx)
    elif cls in ("fabric", "finish"):
        s.colours = {fld: col}
        s.surfaces = {fld: _surf(m, text, use, col)}
    elif cls == "style":
        s.style = {"query": text}
        s.surfaces = {"wood": _surf(m, f"{text}; wood", use)}
        if hx:
            s.colours = {fld: hx}
    elif cls == "light":
        fx = _objects(r, room, attr, cls, text, ch, rlog, S.LAMP_TYPES)
        s.light = S.Light(cct=int(ch["cct"]), power=ch["power"], lamps=ch["lamps"] == "yes", daylight=ch["daylight"],
                          fixtures=fx,
                          hidden=[h for h in S.HIDDEN_LIGHTS if ch.get(f"hidden_{h}") == "yes"],
                          time=ch.get("time", "day"), source=ch.get("source", "daylight"))
    elif cls == "window":

        sf = {"acg": _surf(m, text, use)["acg"], "tint": None} if ch["form"] in ("curtain", "shade") else None
        s.window = S.Window(form=ch["form"], opacity=ch["opacity"], length=ch["length"], surface=sf, colour=col,
                            rise=ch.get("rise", "fold"))
    else:
        s.objects = _objects(r, room, attr, cls, text, ch, rlog)
        if "surfaces" in S.CLASSES[cls]["owns"] and use and hx:
            s.surfaces = {fld: _surf(m, text, use, hx)}
            if "colours" in S.CLASSES[cls]["owns"]:
                s.colours = {fld: hx}
        elif "colours" in S.CLASSES[cls]["owns"] and "surfaces" not in S.CLASSES[cls]["owns"]:
            s.colours = {fld: col}
    if ch.get("proc"):
        s.proc = S.Proc(category=Q.proc_entry(room, attr)["category"], params=dict(ch["proc"]))
    if S.CLASSES[cls]["place"]:
        s.place = S.Place(anchor=ch["anchor"], along=float(ch["along"]), grouping=ch["grouping"], k=int(ch["k"]),
                          symmetry=ch["symmetry"] == "yes", facing=ch["facing"], spacing=ch["spacing"], rank=rank,

                          n=ch.get("per_group") if ch.get("per_group") in S.GROUP_SIZES else None,
                          mix=ch.get("mix"))
    return S.validate(s.to_dict(), room), rlog


def resolve_batch(room, items, jev, tag: str = TAG) -> list:
    r, m = backends()
    qs, keys, own = {}, {}, []
    for i, (attr, cand) in enumerate(items):
        if cand.get("voice") is not None and cand["voice"] not in VOICES:
            raise ValueError(f"{room}.{attr}: voice {cand['voice']!r} not in {VOICES}")
        q, k = Q.questions(room, attr, cand, f"c{i}:")
        qs.update(q)
        keys.update(k)
        own.append(len(q))
    state = {"room": room.replace("_", " "), "task": "fill an open scene spec from a free-text design value"}
    answers, n_req = {}, 0
    for part in Q.batches(qs):
        reply = jev.ask(state, part, tag=tag)
        answers.update(reply.answers)
        n_req += 1
    parsed = [Q.parse(room, attr, answers, keys, f"c{i}:") for i, (attr, _c) in enumerate(items)]

    mqs, mkeys = {}, {}
    for i, ((attr, cand), (ch, _tr)) in enumerate(zip(items, parsed)):
        if Q.needs_main(room, attr, ch):
            q, k = Q.main_question(room, attr, cand, f"c{i}:")
            mqs.update(q)
            mkeys.update(k)


    fqs, fkeys = {}, {}
    for i, ((attr, cand), (ch, _tr)) in enumerate(zip(items, parsed)):
        if f"c{i}:{Q.MAIN}" not in mkeys:
            q, k = PF.questions(room, attr, cand, ch, f"c{i}:")
            fqs.update(q)
            fkeys.update(k)
    mqs.update(fqs)
    for part in Q.batches(mqs):
        reply = jev.ask(state, part, tag=tag)
        answers.update(reply.answers)
        n_req += 1
    f3, k3 = {}, {}
    for i, (attr, cand) in enumerate(items):
        if f"c{i}:{Q.MAIN}" in mkeys:
            Q.apply_main(parsed[i][0], parsed[i][1], answers, mkeys, f"c{i}:")
            own[i] += 1
            q, k = PF.questions(room, attr, cand, parsed[i][0], f"c{i}:")
            f3.update(q)
            k3.update(k)
    for part in Q.batches(f3):
        reply = jev.ask(state, part, tag=tag)
        answers.update(reply.answers)
        n_req += 1
    fkeys.update(k3)
    out = []
    for i, (attr, cand) in enumerate(items):
        qp = f"c{i}:"
        ch, tr = parsed[i]
        furn = PF.parse(answers, fkeys, qp)
        if furn:
            tr["furn"] = furn
            own[i] += sum(len(v) for v in furn.values())
        rank = {}
        for p in S.PLACE_PARAMS:
            qid = qp + p
            if qid in keys:
                pr = answers[qid]["probabilities"]
                rank[p] = {keys[qid][k]: round(float(pr.get(k, 0.0)), 4) for k in keys[qid]}
        spec, rlog = build_spec(room, attr, cand, ch, rank, r, m)
        if furn:
            spec["furn"] = furn
            S.validate(spec, room)
        out.append({"label": cand["label"].strip(), "spec": spec,
                    "trace": {"attr": attr, "cls": spec["cls"], "choices": tr, "retrieval": rlog,
                              "hex": cand.get("hex"), "n_questions": own[i], "n_requests_batch": n_req,
                              **({"voice": cand["voice"]} if cand.get("voice") else {})}})
    return out


def resolve(room, attr, cand, jev, tag: str = TAG) -> dict:
    return resolve_batch(room, [(attr, cand)], jev, tag)[0]
