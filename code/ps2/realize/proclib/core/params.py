from __future__ import annotations

import dataclasses
import itertools
import typing
from dataclasses import dataclass


@dataclass(frozen=True)
class ParamSpec:
    values: tuple
    descs: tuple
    labels: tuple = ()
    ordered: bool = False
    axis: str = ""
    level: str = "object"
    affects_dims: bool = False
    default: str | None = None
    note: str = ""

    def __post_init__(self):
        if len(self.descs) != len(self.values):
            raise ValueError(f"ParamSpec {self.values}: {len(self.descs)} descriptions for {len(self.values)} values")
        if self.labels and len(self.labels) != len(self.values):
            raise ValueError(f"ParamSpec {self.values}: labels length")
        if self.ordered and not self.axis:
            raise ValueError(f"ParamSpec {self.values}: ordered parameter needs an axis")
        if self.level not in ("object", "room"):
            raise ValueError(f"level must be object or room, not {self.level!r}")
        if self.default is not None and self.default not in self.values:
            raise ValueError(f"default {self.default!r} not in {self.values}")
        if len(set(self.values)) != len(self.values):
            raise ValueError(f"duplicate values {self.values}")

    @property
    def dflt(self) -> str:
        return self.default if self.default is not None else self.values[0]

    def label(self, v) -> str:
        i = self.values.index(v)
        return self.labels[i] if self.labels else v.replace("_", " ")

    def desc(self, v) -> str:
        return self.descs[self.values.index(v)]

    def nearest(self, v, allowed) -> str:
        allowed = [a for a in self.values if a in set(allowed)]
        if not allowed:
            raise ValueError(f"no allowed value among {self.values}")
        if v in allowed:
            return v
        if not self.ordered or v not in self.values:
            return allowed[0]
        i = self.values.index(v)
        return min(allowed, key=lambda a: (abs(self.values.index(a) - i), self.values.index(a)))

    def to_json(self) -> dict:
        return {"values": [{"value": v, "label": self.label(v), "desc": self.desc(v)} for v in self.values],
                "ordered": self.ordered, "axis": self.axis, "level": self.level,
                "affects_dims": self.affects_dims, "default": self.dflt}


def spec(*pairs, **kw) -> ParamSpec:
    return ParamSpec(values=tuple(p[0] for p in pairs), descs=tuple(p[1] for p in pairs), **kw)


def literal_values(Params, name) -> tuple:
    hints = typing.get_type_hints(Params, include_extras=False)
    t = hints[name]
    if typing.get_origin(t) is not typing.Literal:
        raise TypeError(f"{Params.__name__}.{name} is not typed as Literal[...]")
    return typing.get_args(t)


def validate(Params, PARAMS: dict, n_values=(3, 6)) -> list:
    errs = []
    if not dataclasses.is_dataclass(Params) or not Params.__dataclass_params__.frozen:
        errs.append("Params must be a frozen dataclass")
        return errs
    fields = {f.name: f for f in dataclasses.fields(Params)}
    if set(fields) != set(PARAMS):
        errs.append(f"fields {sorted(fields)} != PARAMS {sorted(PARAMS)}")
    for name, ps in PARAMS.items():
        if name not in fields:
            continue
        try:
            lv = literal_values(Params, name)
        except TypeError as e:
            errs.append(str(e))
            continue
        if tuple(lv) != tuple(ps.values):
            errs.append(f"{name}: Literal {lv} != values {ps.values}")
        if fields[name].default != ps.dflt:
            errs.append(f"{name}: dataclass default {fields[name].default!r} != spec default {ps.dflt!r}")
        if not (n_values[0] <= len(ps.values) <= n_values[1]) and not ps.note:
            errs.append(f"{name}: {len(ps.values)} values (allowed {n_values}) without a note")
    return errs


def defaults(PARAMS: dict) -> dict:
    return {k: ps.dflt for k, ps in PARAMS.items()}


def combos(PARAMS: dict, allowed: dict | None = None, level=None):
    names = [k for k, ps in PARAMS.items() if level is None or ps.level == level]
    vals = [[v for v in PARAMS[k].values if not allowed or k not in allowed or v in allowed[k]] for k in names]
    for t in itertools.product(*vals):
        yield dict(zip(names, t))


def n_combos(PARAMS: dict, allowed: dict | None = None) -> int:
    n = 1
    for k, ps in PARAMS.items():
        n *= len([v for v in ps.values if not allowed or k not in allowed or v in allowed[k]])
    return n


def as_params(Params, d: dict):
    names = {f.name for f in dataclasses.fields(Params)}
    return Params(**{k: v for k, v in d.items() if k in names})


def to_dict(params) -> dict:
    return dataclasses.asdict(params)
