from __future__ import annotations

import hashlib
import importlib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable

from ..methods.base import Method

OURS: dict[str, tuple[str, str]] = {"ours": ("ps2.methods.ours", "PreferenceSceneMethod"),
                                    "editor": ("ps2.editor", "EditorMethod"),
                                    "editor_b1": ("ps2.editor_b1", "EditorB1Method")}

REFERENCE: dict[str, tuple[str, str]] = {"constant_plan": ("ps2.runner.reference", "ConstantPlan")}
_CUSTOM: dict[str, Callable[..., Method]] = {}
_LABEL_RE = re.compile(r"^[A-Za-z0-9_.+-]+$")


def _baselines() -> tuple[dict[str, tuple[str, str]], str | None]:
    try:
        mod = importlib.import_module("ps2.methods.registry")
        return dict(mod.BASELINES), None
    except Exception as e:
        return {}, f"ps2.methods.registry not importable ({type(e).__name__}: {e}); baselines unavailable"


def table() -> dict[str, tuple[str, str]]:
    base, _ = _baselines()
    return {**base, **OURS, **REFERENCE}


def known() -> list[str]:
    return sorted(set(table()) | set(_CUSTOM))


def register(name: str, factory: Callable[..., Method]) -> None:
    _CUSTOM[name] = factory


def unregister(name: str) -> None:
    _CUSTOM.pop(name, None)


@dataclass(frozen=True)
class MethodSpec:
    label: str
    name: str
    kwargs: dict[str, Any] = field(default_factory=dict)

    def config(self) -> dict[str, Any]:
        return {"label": self.label, "name": self.name, "kwargs": self.kwargs}


def parse_spec(text: str) -> MethodSpec:
    name, _, js = text.partition(":")
    name = name.strip()
    kwargs: dict[str, Any] = {}
    if js.strip():
        kwargs = json.loads(js)
        if not isinstance(kwargs, dict):
            raise ValueError(f"method spec {text!r}: arguments must be a JSON object")
    label = kwargs.pop("label", None)
    if label is None:
        label = name if not kwargs else f"{name}-{hashlib.sha256(json.dumps(kwargs, sort_keys=True).encode()).hexdigest()[:8]}"
    if not _LABEL_RE.match(label):
        raise ValueError(f"method label {label!r} may contain only letters, digits and _ . + -")
    return MethodSpec(label=label, name=name, kwargs=kwargs)


def build(spec: MethodSpec, K: int) -> Method:
    if spec.name in _CUSTOM:
        return _CUSTOM[spec.name](K=K, **spec.kwargs)
    tab = table()
    if spec.name not in tab:
        _, err = _baselines()
        raise KeyError(f"unknown method {spec.name!r}; known: {known()}" + (f"; {err}" if err else ""))
    mod, cls = tab[spec.name]
    return getattr(importlib.import_module(mod), cls)(K=K, **spec.kwargs)


def check(spec: MethodSpec, K: int) -> str | None:
    try:
        m = build(spec, K)
    except Exception as e:
        return f"{type(e).__name__}: {e}"
    if not isinstance(m, Method):
        return f"{type(m).__name__} does not subclass ps2.methods.base.Method"
    return None


def class_path(m: Method) -> str:
    return f"{type(m).__module__}.{type(m).__qualname__}"
