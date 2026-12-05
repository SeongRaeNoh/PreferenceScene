from __future__ import annotations

import json
import os
import sys
import time

from . import core, spec2

W = str(__import__("pathlib").Path(__file__).resolve().parents[3])
SCHEMA_DIR = f"{W}/bench/schema_v2"
OUT = os.path.join(core.DATA, "jev_v2.json")
STYLE_TXT = {
    "mid_century_modern": "mid-century modern: 1950s-60s walnut or teak, tapered legs, organic shapes",
    "scandinavian": "scandinavian: light wood, white, simple soft rounded forms",
    "japandi": "japandi: low natural wood, muted earthy colours, calm Japanese-Scandinavian blend",
    "modern_minimalist": "modern minimalist: plain flat surfaces, clean lines, no ornament",
    "contemporary": "contemporary: current mainstream modern design",
    "industrial": "industrial: black metal, raw wood, utilitarian shapes",
    "rustic_farmhouse": "rustic farmhouse: weathered wood, country, cosy",
    "bohemian": "bohemian: eclectic, patterned textiles, handmade, rattan",
    "traditional_classic": "traditional classic: carved wood, classic silhouettes",
    "art_deco_glam": "art deco or glam: geometric luxury, velvet, brass, mirror",
    "coastal": "coastal: white and blue, light woods, beach feel",
    "victorian_antique": "victorian antique: ornate dark carved wood, antique pieces",
    "french_country": "french country: painted distressed wood, curved legs",
    "asian_oriental": "asian oriental: lacquer and oriental motifs",
    "retro_pop": "retro pop: bright 1960s-70s plastic and bold colours",
    "kids_playful": "kids playful: children's toys and furniture, bright and rounded",
    "none": "no particular style"}
MAT_TXT = {m: m for m in core.MATERIALS}
MAT_TXT.update(fabric="fabric or upholstery", plant="plants", other="other material")
COL_TXT = {c: c.replace("_", " ") for c in core.COLOURS}
COL_TXT.update(cream_beige="cream or beige", brown_wood="brown or wood tone", multicolour="many colours")
GENERIC = {"style", "palette", "material", "floor", "wall", "light", "decor", "mood", "window", "art_style"}


def schemas() -> dict:
    out = {}
    for room in spec2.SPEC:
        out[room] = json.load(open(f"{SCHEMA_DIR}/{room}.json"))
    return out


def mat_options(fam, tag=None) -> dict:
    out = {}
    for m in core.catalog()["materials"]:
        if m["family"] in fam and (tag is None or tag in m["tags"] or (tag == "herringbone" and "chevron" in m["tags"])):
            out[m["id"]] = f"{m['name']}; tags: {', '.join(t for t in m['tags'] if not t.isdigit())[:120]}; colour: {m['colour_desc']}"
    return out


def rug_options() -> dict:
    return {r["id"]: f"{r['shape_words']} rug, {r['colour_desc']} field ({', '.join(r['tags'][:6])})"
            + (f", {r['border_family']} border" if r.get("border") else "") for r in core.catalog()["rugs"]}


def asset_options(t, cap=200) -> tuple[dict, dict]:
    pool = sorted(core.pool(t), key=lambda a: (-(a.get("pp_score") or 0), a["uid"]))[:cap]
    keys = {f"a{i}": a["uid"] for i, a in enumerate(pool)}
    crit = {f"a{i}": f"{(a.get('description_clean') or a.get('sk_name') or t)[:110]} "
                     f"({a['size_w_m']:.2f} x {a['size_d_m']:.2f} x {a['size_h_m']:.2f} m)" for i, a in enumerate(pool)}
    return crit, keys


def Q(instr, crit):
    return {"type": "choice", "instructions": instr, "criteria": crit}


def questions(room, attr, value, kind, params) -> tuple[dict, dict]:
    qs, keymaps = {}, {}
    if kind in ("style", "art_style"):
        qs["styles"] = Q("Which furniture style label best fits the furniture and decor of a room with this "
                         "design-style value?", STYLE_TXT)
        qs["materials"] = Q("Which material label best describes the main visible material of furniture in a room "
                            "with this design-style value?", MAT_TXT)
    if kind == "palette":
        qs["colours"] = Q("Which colour label best describes the textiles and decorative objects of a room with this "
                          "colour palette?", COL_TXT)
    if kind == "material":
        qs["materials"] = Q("Which material label best describes the main visible material of the furniture for this "
                            "material value?", MAT_TXT)
    surf = []
    if kind in ("floor", "counter", "backsplash") and params.get("fam"):
        surf.append(("surface", params))
    if kind == "wall":
        for k in ("walls", "accent"):
            if params.get(k):
                surf.append((k, params[k]))
    if kind == "bath_surface":
        for k in ("walls", "floor", "accent"):
            if params.get(k) and params[k].get("fam"):
                surf.append((k, params[k]))
    for k, p in surf:
        if not isinstance(p, dict) or not p.get("fam"):
            continue
        opts = mat_options(p["fam"], p.get("tag"))
        if len(opts) >= 2:
            qs[k] = Q(f"Which material best matches this description: {p['q']}?", opts)
    if kind == "light":
        qs["hdri"] = Q("Which environment light (HDRI) best matches the light character of this lighting value?",
                       {h["id"]: h["description"][:200] for h in core.catalog()["hdris"]})
    if kind == "window" and params.get("kind") in ("sheer", "layered", "velvet"):
        want = {"sheer": "thin white or very light fabric", "layered": "beige or natural linen fabric",
                "velvet": "thick dark richly coloured heavy fabric"}[params["kind"]]
        qs["fabric"] = Q(f"Which curtain fabric best matches: {want}?",
                         {c["uid"]: c["description"] for c in core.catalog()["curtains"]})
    if params.get("rug") or params.get("rug_q"):
        qs["rug"] = Q("Which rug design best fits " + (params.get("rug_q") or "this value") + "?", rug_options())
    for slot, t, query in spec2.ASSET_Q.get((room, attr, value), []):
        crit, keys = asset_options(t)
        qs[f"asset:{slot}"] = Q(f"Which {t.replace('_', ' ')} asset best matches: {query}? The value description "
                                f"is in the state.", crit)
        keymaps[f"asset:{slot}"] = keys
    return qs, keymaps


def global_questions() -> list:
    out = []
    wood = mat_options(["Wood"])
    for tone, txt in (("light", "pale light natural wood such as birch, ash or light oak, for furniture"),
                      ("mid", "medium brown wood such as oak or teak, for furniture"),
                      ("dark", "dark wood such as walnut or wenge, for furniture")):
        out.append((f"wood_{tone}", {"use": "furniture wood"}, {"surface": Q(f"Which material is {txt}?", wood)}))
    fab = mat_options(["Fabric", "Leather"])
    for kind, txt in (("linen", "natural beige or off-white linen upholstery"), ("cotton", "plain light cotton fabric"),
                      ("velvet", "soft dense velvet-like upholstery fabric"), ("leather", "brown or black leather"),
                      ("plastic", "smooth plain fabric"), ("felt", "felt or wool fabric for acoustic wall panels")):
        out.append((f"uph_{kind}", {"use": "upholstery"}, {"surface": Q(f"Which material is {txt}?", fab)}))
    out.append(("steel", {"use": "kitchen counter"}, {"surface": Q("Which material is brushed stainless steel?",
                                                                    mat_options(["Metal"]))}))
    for name, (t, query) in spec2.FIXTURE_Q.items():
        crit, keys = asset_options(t)
        out.append((f"fx_{name}", {"use": "light fixture", "keys": keys},
                    {"asset": Q(f"Which {t.replace('_', ' ')} asset best matches: {query}?", crit)}))
    return out


def run_jev():
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from jev import JevClient
    c = JevClient()
    sch = schemas()
    out = {"model": "jev-1.13.0", "values": {}, "global": {}, "log": {}}
    t0 = time.time()
    n = 0
    for room, attrs in spec2.SPEC.items():
        for attr, (kind, vals) in attrs.items():
            for value, params in vals.items():
                if value not in sch[room]["attributes"][attr]:
                    raise SystemExit(f"{room}.{attr}: {value!r} not in schema v2")
                p = params if isinstance(params, dict) else {}
                qs, keymaps = questions(room, attr, value, kind, p)
                if not qs:
                    continue
                state = {"room": room.replace("_", " "), "attribute": attr.replace("_", " "), "value": value,
                         "description": sch[room]["descriptions"][attr][value]}
                r = c.ask(state, qs, tag="ps2.realizer.table")
                n += 1
                ans = {}
                for qid, a in r.answers.items():
                    pr = a.get("probabilities") or {}
                    if qid in keymaps:
                        pr = {keymaps[qid][k]: v for k, v in pr.items() if k in keymaps[qid]}
                    ans[qid] = {k: round(v, 4) for k, v in sorted(pr.items(), key=lambda kv: -kv[1]) if v >= 0.005}
                out["values"].setdefault(room, {}).setdefault(attr, {})[value] = ans
    for name, state, qs in global_questions():
        keys = state.pop("keys", None)
        r = c.ask(state, qs, tag="ps2.realizer.table")
        n += 1
        pr = r.answers[list(qs)[0]].get("probabilities") or {}
        if keys:
            pr = {keys[k]: v for k, v in pr.items() if k in keys}
        out["global"][name] = {k: round(v, 4) for k, v in sorted(pr.items(), key=lambda kv: -kv[1]) if v >= 0.005}
    out["log"] = {"requests": n, "meter": c.meter.snapshot(),
                  "seconds": round(time.time() - t0, 1), "date": time.strftime("%Y-%m-%d %H:%M")}
    json.dump(out, open(OUT, "w"), indent=0, sort_keys=False)
    print(json.dumps(out["log"]))


def write_table():
    from . import realize
    sch = schemas()
    tab = {"format": "ps2-realization-table/1", "schema": "bench/schema_v2", "jev": "realize/data/jev_v2.json",
           "rooms": {}}
    md = ["# Realization table v1 (schema v2): attribute value -> scene operators", "",
          "Generated by `code/ps2/realize/table_build.py write` from `realize/spec2.py` (design parameters), "
          "`realize/rooms.py` (layout and fixture builders) and `realize/data/jev_v2.json` (JEV catalogue choices, "
          "model jev-1.13.0). Every catalogue id below is the top JEV choice; the realizer uses the cached "
          "probabilities and is deterministic. Other attributes stay at the room default when one value is shown.", ""]
    for room in spec2.SPEC:
        tab["rooms"][room] = {}
        md += [f"## {room}", "", "| attribute | value | operators |", "|---|---|---|"]
        for attr, (kind, vals) in spec2.SPEC[room].items():
            tab["rooms"][room][attr] = {}
            for value in sch[room]["attributes"][attr]:
                ops = realize.operators(room, attr, value)
                tab["rooms"][room][attr][value] = {"kind": kind, "desc": sch[room]["descriptions"][attr][value],
                                                   "operators": ops}
                txt = "; ".join(f"{k}: {v}" if not isinstance(v, (dict, list)) else f"{k}: {json.dumps(v)}"
                                for k, v in ops.items())
                md.append(f"| {attr} | {value} | {txt.replace('|', '/')} |")
        md.append("")
    json.dump(tab, open(f"{W}/bench/realization_table_v1.json", "w"), indent=1)
    open(f"{W}/bench/realization_table_v1.md", "w").write("\n".join(md) + "\n")
    print("rows:", sum(len(v) for r in tab["rooms"].values() for v in r.values()))


if __name__ == "__main__":
    {"jev": run_jev, "write": write_table}[sys.argv[1]]()
