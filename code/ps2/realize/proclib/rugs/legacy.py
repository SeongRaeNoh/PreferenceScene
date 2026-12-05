from __future__ import annotations

from . import spec as _S


def constrain(room, plan, slot=None):
    if slot is None:
        return {}
    k = _S.kind_of(slot)
    pats = list(_S.PARAMS["pattern"].values)
    if k == "big" or plan.get("flooring") == "Large Patterned Rug" or plan.get("flooring_type") == \
            "Large Patterned Rug":
        pats.remove("solid")
    if (slot.tokens or {}).get("ornament") == "plain" and "medallion" in pats:
        pats.remove("medallion")
    out = {"kind": (k,), "pattern": tuple(pats)}
    if k == "bath":
        out.update(pattern=("solid", "border"), pile=("flat",))
    return out
