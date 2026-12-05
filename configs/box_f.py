import collections, hashlib, importlib.util, json, math, os, sys
S2 = os.environ.get("PS2_BOX_LIBS", os.path.dirname(os.path.abspath(__file__)))
PIN = {"geometry": "78eb95c8f40ff61bcef59a8720628b25", "mesh_collision_l1": "36b4a2f9172edd3d26f15efc911fb6c3"}
BULB = "lamp_bulb"


def _load():
    mods, path0, had = {}, list(sys.path), sys.modules.get("geometry")
    for name in ("geometry", "mesh_collision_l1"):
        f = f"{S2}/{name}.py"
        if hashlib.md5(open(f, "rb").read()).hexdigest() != PIN[name]:
            raise RuntimeError(f"{f} is not md5 {PIN[name]}")
        sp = importlib.util.spec_from_file_location(name, f)
        m = importlib.util.module_from_spec(sp)
        if name == "geometry":
            sys.modules["geometry"] = m
        sp.loader.exec_module(m)
        mods[name] = m
    sys.path[:] = path0
    if had is None:
        sys.modules.pop("geometry", None)
    else:
        sys.modules["geometry"] = had
    return mods["geometry"], mods["mesh_collision_l1"]


try:
    G, M = _load()
except FileNotFoundError:
    G = M = None


def _cls(o):
    t = o.get("type")
    if o.get("on") or o.get("placement") == "on_top":
        return "support"
    if o.get("placement") == "wall_mounted" and o.get("layer") is None:
        return "wall"
    if o.get("layer") is None and o.get("placement") != "ceiling" and t not in ("ceiling_lamp", "rug"):
        return "floor"
    return "other"


def added_ids(ctl, dense):
    tr = ((dense.get("meta") or {}).get("open") or {}).get("dens1") or {}
    fill = tr.get("fill") or {}
    ids = {x[2] for x in (tr.get("furnish") or {}).get("placed", [])}
    want = len(ids) + sum(len(r.get("placed") or []) for r in fill.get("tops") or []) + \
        len((fill.get("walls") or {}).get("placed") or [])
    ca = collections.Counter(str(o.get("asset")) for o in ctl["objects"])
    ci = collections.Counter((o.get("type"), o["id"]) for o in ctl["objects"])
    rest = []
    for o in dense["objects"]:
        if o["id"] in ids:
            continue
        if ca[str(o.get("asset"))] > 0:
            ca[str(o.get("asset"))] -= 1
        else:
            rest.append(o)
    for o in rest:
        if ci[(o.get("type"), o["id"])] > 0 and str(o.get("asset", "")).startswith("ps2:"):
            continue
        ids.add(o["id"])
    return ids, want


def one(scene, added=frozenset()):
    objs = [o for o in scene["objects"] if o.get("type") != BULB]
    g = G.scene_metrics(dict(scene, objects=objs))
    cnt = [o for o in objs if G.counted(o)]
    fl = [G.flat(o) for o in cnt]
    pairs, hit = [], set()
    for i in range(len(cnt)):
        for j in range(i + 1, len(cnt)):
            a, b = cnt[i], cnt[j]
            if fl[i] or fl[j] or not M.box_pair(a, b):
                continue
            hit |= {a["id"], b["id"]}
            rel = "own support" if (a.get("on") == b["id"] or b.get("on") == a["id"]) else \
                "one support" if (a.get("on") and a.get("on") == b.get("on")) else "|".join(sorted((_cls(a), _cls(b))))
            org = "|".join(sorted(("added" if a["id"] in added else "ctl", "added" if b["id"] in added else "ctl")))
            ta, tb = sorted((str(a.get("type")), str(b.get("type"))))
            pairs.append([ta, tb, rel, org])
    na = sum(1 for o in cnt if o["id"] in added)
    return {"n_obj": g["n_obj"], "n_hit": g["n_collided_obj"], "cr": g["cr"], "or": g["or"], "n_pairs": g["n_cn_pairs"],
            "pairs_equal_geom": len(pairs) == g["n_cn_pairs"] and len(hit) == g["n_collided_obj"],
            "n_added": na, "n_added_hit": sum(1 for i in hit if i in added),
            "n_ctl": len(cnt) - na, "n_ctl_hit": sum(1 for i in hit if i not in added), "pairs": pairs}


def report(ctl, dense):
    if G is None:
        return {"ctl": collections.defaultdict(lambda: None), "dense": collections.defaultdict(lambda: None)}
    ids, want = added_ids(ctl, dense)
    d = one(dense, frozenset(ids))
    d["n_added_trace"] = want
    return {"ctl": one(ctl), "dense": d}


def summary(rows, name):
    n = len(rows)
    C = collections.Counter
    ms = lambda xs: (sum(xs) / len(xs), (sum((x - sum(xs) / len(xs)) ** 2 for x in xs) / (len(xs) - 1)) ** 0.5 / math.sqrt(len(xs)) if len(xs) > 1 else 0.0)
    c, d = [r["box"]["ctl"] for r in rows], [r["box"]["dense"] for r in rows]
    L = [f"# box test, {name}: n = {n} scenes; lamp bulbs left out; per scene, then the mean over scenes (lower is better)", ""]
    L.append(f"- Box % (share of a scene's objects in a box collision): control {ms([x['cr'] for x in c])[0]:.2f}, dense {ms([x['cr'] for x in d])[0]:.2f}; "
             f"dense - control {ms([y['cr'] - x['cr'] for x, y in zip(c, d)])[0]:+.2f} +- {ms([y['cr'] - x['cr'] for x, y in zip(c, d)])[1]:.2f} (SE over scenes)")
    L.append(f"- objects per scene: control {ms([x['n_obj'] for x in c])[0]:.2f}, dense {ms([x['n_obj'] for x in d])[0]:.2f}; out of bounds %: control {ms([x['or'] for x in c])[0]:.2f}, dense {ms([x['or'] for x in d])[0]:.2f}")
    sa, sh = sum(x["n_added"] for x in d), sum(x["n_added_hit"] for x in d)
    so, soh = sum(x["n_ctl"] for x in d), sum(x["n_ctl_hit"] for x in d)
    co, coh = sum(x["n_obj"] for x in c), sum(x["n_hit"] for x in c)
    L.append(f"- pooled over the scenes: objects of the control scenes in a box collision {coh} of {co} = {100 * coh / max(1, co):.2f} %; "
             f"added objects of the dense scenes {sh} of {sa} = {100 * sh / max(1, sa):.2f} %; plan objects of the dense scenes {soh} of {so} = {100 * soh / max(1, so):.2f} %")
    per = [100 * x["n_added_hit"] / x["n_added"] for x in d if x["n_added"]]
    L.append(f"- share of a scene's added objects in a box collision, mean over the {len(per)} scenes with an added object: {ms(per)[0] if per else float('nan'):.2f} %")
    L.append(f"- box pairs: control {sum(x['n_pairs'] for x in c)}, dense {sum(x['n_pairs'] for x in d)}")
    L.append(f"- dense pairs by relation and origin: {dict(sorted(C((p[2], p[3]) for x in d for p in x['pairs']).items()))}")
    L.append(f"- control pairs by relation: {dict(sorted(C(p[2] for x in c for p in x['pairs']).items()))}")
    L.append(f"- dense pairs with an added object, by types (top 15): {C(p[0] + '|' + p[1] + ' (' + p[2] + '; ' + p[3] + ')' for x in d for p in x['pairs'] if 'added' in p[3]).most_common(15)}")
    L.append(f"- checks: pair list equals geometry.scene_metrics in {sum(x['pairs_equal_geom'] for x in c + d)} of {2 * n} scenes; "
             f"added objects by the origin rule equal the build trace in {sum(x['n_added'] == x['n_added_trace'] for x in d)} of {n} scenes "
             f"(sum {sa} against {sum(x['n_added_trace'] for x in d)})")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    labels, outf = sys.argv[1:3]
    rows = []
    for f in json.load(open(labels)):
        rows.append({"label": f["label"], "box": report(json.load(open(f["scene_ctl"])), json.load(open(f["scene_dense"])))})
    with open(outf, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print(summary(rows, labels))
