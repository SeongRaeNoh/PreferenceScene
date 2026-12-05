from __future__ import annotations

import json
import os
import threading
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from .belief import FLOOR, floored
from .schema import Task

COND_QUESTION = ("A {room} already has the choices in `already_chosen`. Which {attr} keeps the same style, era, "
                 "colour family and level of decoration as those choices?")


def option_order(n: int, order: int) -> list[int]:
    idx = list(range(n))
    if order in (2, 3):
        idx = idx[n // 2:] + idx[:n // 2]
    if order in (1, 3):
        idx = idx[::-1]
    return idx


def stated_values(logpi: Sequence[Sequence[float]], s: Sequence[float], threshold: float = 0.5) -> dict[int, int]:
    return {j: int(np.argmax(logpi[j])) for j in range(len(logpi)) if float(s[j]) >= threshold}


def _value_text(a: Any, j: int) -> str:
    d = a.description(j)
    return f"{a.values[j]}: {d}" if d else a.values[j]


def cond_request(task: Task, definitions: Mapping[str, str], stated: Mapping[int, int], order: int = 0
                 ) -> tuple[dict[str, Any], dict[str, Any]]:
    s = task.schema
    ats = s.attributes
    state = {"room_type": s.room_label,
             "already_chosen": {ats[j].label: _value_text(ats[j], v) for j, v in stated.items()}}
    qs: dict[str, Any] = {}
    for j, a in enumerate(ats):
        if j in stated:
            continue
        qs[f"prior:{a.name}"] = {
            "type": "choice",
            "instructions": {"question": COND_QUESTION.format(attr=a.label, room=s.room_label),
                             "definition": definitions[a.name]},
            "criteria": {a.values[k]: a.description(k) or a.values[k] for k in option_order(len(a.values), order)}}
    return state, qs


_TABLES: dict[tuple[str, float], dict] = {}
_LOCK = threading.Lock()


def load_table(path: str | Path) -> dict:
    p = str(Path(path).resolve())
    key = (p, os.stat(p).st_mtime)
    with _LOCK:
        if key not in _TABLES:
            t = json.loads(Path(p).read_text(encoding="utf-8"))
            if not {"styles", "orders", "tables", "definitions"} <= set(t):
                raise ValueError(f"{p} is not a style table (scripts/p1/build_table.py)")
            _TABLES.clear()
            _TABLES[key] = t
        return _TABLES[key]


def style_mixture(table: Mapping[str, Any], order: int, task: Task, stated: Mapping[int, int]) -> list[np.ndarray]:
    tab = table["tables"][str(order)][task.schema.room_type]
    ats = task.schema.attributes
    styles = list(table["styles"])
    lw = np.array([sum(float(np.log(tab[k][ats[j].name][v])) for j, v in stated.items()) for k in styles])
    w = np.exp(lw - lw.max())
    w = w / w.sum()
    out = []
    for a in ats:
        p = sum(wk * np.asarray(tab[k][a.name], float) for wk, k in zip(w, styles))
        out.append(np.log(p / p.sum()))
    return out


def conditioned_logpi(task: Task, logpi: Sequence[Sequence[float]], s: Sequence[float], threshold: float, client: Any,
                      table_path: str | Path, floor: float = FLOOR) -> tuple[list[np.ndarray], dict[str, Any]]:
    table = load_table(table_path)
    ats = task.schema.attributes
    stated = stated_values(logpi, s, threshold)
    base = [np.asarray(x, float) for x in logpi]
    rec: dict[str, Any] = {"source": "cond", "table": str(table_path), "requests": 0, "input_tokens": 0,
                           "stated": {ats[j].name: ats[j].values[v] for j, v in stated.items()}}
    if not stated or len(stated) == len(ats):
        return base, rec
    definitions = table["definitions"][task.schema.room_type]
    orders = [int(o) for o in table["orders"]]
    c_style = [np.zeros_like(x) for x in base]
    f_bayes = [np.zeros_like(x) for x in base]
    for order in orders:
        state, qs = cond_request(task, definitions, stated, order)
        r = client.ask(state, qs, tag="ps2.prior_cond")
        rec["requests"] += 1
        rec["input_tokens"] += int(getattr(r, "input_tokens", 0) or 0)
        for j, a in enumerate(ats):
            x = r.answers.get(f"prior:{a.name}")
            lp = np.log(floored(x.get("probabilities") or {}, a.values, floor)) if j not in stated and x else base[j]
            c_style[j] = c_style[j] + lp / len(orders)
        for j, lp in enumerate(style_mixture(table, order, task, stated)):
            f_bayes[j] = f_bayes[j] + lp / len(orders)
    out = []
    for c, f in zip(c_style, f_bayes):
        z = 0.5 * (c + f)
        m = float(z.max())
        out.append(z - (m + float(np.log(np.exp(z - m).sum()))))
    return out, rec
