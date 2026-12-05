from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

NA, NC, ATTACH, ATTACH2 = 16, 12, 0.5, 0.3
SCOPES = Path(__file__).with_name("b1_scopes.json")
MAP_TAG = "ps2.b1_map"
PROMPTS = ("cover", "plain")
RULES = ("p2", "p3")

PROMPT = """You are an interior designer. The brief (the same text the other systems receive):
{brief}

First write 4 design directions this person might want, each a style and a mood in one sentence. Make the 4 directions clearly different from each other.

Then name the {na} visible design aspects of this room that matter most for this person: things a viewer of the finished room can see. Start with the aspects that shape the look of the whole room, then smaller details.{cover} The aspects must not overlap.

For every aspect, write {nc} candidate choices for this person:
- The first 6 candidates are what this person most likely wants, given the request, the description and the 4 directions, ordered from the most to the least likely.
- The last 6 candidates span the range of what different people commonly choose for this aspect, whatever this person's taste: each comes from a different family of choices (a different colour family, material, shape or arrangement), ordered from the most to the least likely for this person.
- Every candidate must look different in the room from every other candidate of the same aspect; no two candidates may be described with the same words.
- Each candidate has a short label (2-5 words), one sentence that describes only what a viewer sees in the room, and the hex code of its main colour if it names a colour (otherwise null).

Output only JSON: {{"directions": [{{"style": "...", "mood": "..."}}, ...4 items], "aspects": [{{"aspect": "...", "scope": "what this aspect decides, in one sentence", "candidates": [{{"label": "...", "look": "...", "hex": "#rrggbb or null"}}, ...{nc} items]}}, ...{na} items]}}"""

COVER = (" Together the aspects must cover what the room is made of (the finishes of the floor and the walls), its "
         "colours, its furniture and how the furniture is arranged, its light and its decoration.")


def prompt_text(brief: str, variant: str) -> str:
    if variant not in PROMPTS:
        raise ValueError(f"prompt {variant!r} not in {PROMPTS}")
    return PROMPT.format(brief=brief, na=NA, nc=NC, cover=COVER if variant == "cover" else "")


def seed_of(*parts: Any) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def human(a: str) -> str:
    return a.replace("_", " ")


def parse_obj(text: str):
    s, e = text.find("{"), text.rfind("}")
    if s < 0 or e <= s:
        return None
    body = text[s:e + 1]
    for t in (body, re.sub(r',\s*null\s*}', ', "hex": null}', re.sub(r',\s*("#[0-9A-Fa-f]{3,8}")\s*}', r', "hex": \1}', body))):
        try:
            return json.loads(t, strict=False)
        except json.JSONDecodeError:
            continue
    return salvage(body)


HEX6 = re.compile(r"#[0-9A-Fa-f]{6}\b")


def salvage(body: str):
    am = list(re.finditer(r'"aspect"\s*:\s*"([^"]+)"', body))
    if not am:
        return None
    aspects = []
    for i, m in enumerate(am):
        blk = body[m.end(): am[i + 1].start() if i + 1 < len(am) else len(body)]
        sm = re.search(r'"scope"\s*:\s*"([^"]*)"', blk)
        lm = list(re.finditer(r'"?label"?\s*:?\s*"([^"]+)"', blk))
        cands = []
        for j, l in enumerate(lm):
            seg = blk[l.end(): lm[j + 1].start() if j + 1 < len(lm) else len(blk)]
            km = re.search(r'"?look"?\s*:\s*"([^"]*)"', seg)
            look = km.group(1) if km else ""
            hm = HEX6.search(seg)
            look = re.sub(r"\s*(#[0-9A-Fa-f]{6}|null)\s*$", "", look).strip()
            cands.append({"label": l.group(1).strip(), "look": look, "hex": hm.group(0) if hm else None})
        aspects.append({"aspect": m.group(1).strip(), "scope": sm.group(1) if sm else "", "candidates": cands,
                        "salvaged": True})
    return {"directions": None, "aspects": aspects}


def aspects_of(obj) -> list[dict]:
    if not isinstance(obj, dict) or not isinstance(obj.get("aspects"), list):
        return []
    return [a for a in obj["aspects"] if isinstance(a, dict)]


def map_questions(room: str, comps: list[str], aspects: list[dict]) -> tuple[dict, dict]:
    scope = json.loads(SCOPES.read_text())[room]
    crit = {c: f"{human(c)}: {scope[c]}" for c in comps}
    crit["none"] = "none of these parts"
    rl = human(room)
    qs = {}
    for i, a in enumerate(aspects[:NA]):
        ex = ", ".join(str(c.get("label", "")) for c in (a.get("candidates") or [])[:3] if isinstance(c, dict))
        qs[f"a{i:02d}"] = {"type": "choice", "criteria": crit, "instructions":
                           f"A design aspect of a {rl}: \"{a.get('aspect', '')}\" ({a.get('scope', '')}; for example: "
                           f"{ex}). Which part of the {rl} does this aspect decide? Choose \"none of these parts\" "
                           f"if it decides none of them."}
    return {"room_type": rl}, qs


def attach(comps: list[str], probs: list[dict], rule: str = "p3") -> dict[str, list[tuple[int, float, str]]]:
    if rule not in RULES:
        raise ValueError(f"attach rule {rule!r} not in {RULES}")
    out: dict[str, list] = {c: [] for c in comps}
    probs = probs[:NA]
    for i, p in enumerate(probs):
        if not p:
            continue
        c, pc = max(p.items(), key=lambda kv: kv[1])
        if c != "none" and pc >= ATTACH and c in out:
            out[c].append((i, float(pc), "top"))
    out = {c: sorted(v, key=lambda t: -t[1]) for c, v in out.items()}
    if rule == "p3":
        for c in out:
            have = {i for i, _, _ in out[c]}
            best = max(((float(p.get(c, 0.0)), i) for i, p in enumerate(probs) if i not in have), default=(0.0, None))
            if best[1] is not None and best[0] >= ATTACH2:
                out[c].append((best[1], best[0], "extra"))
    return out
