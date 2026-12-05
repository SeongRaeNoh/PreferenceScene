from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from .schema import Plan, Schema, Task

FLOOR = 0.005
SIGMAS = (1.0, 2.0, 3.0)
NOT_ADDRESSED = "not_addressed"
NEG_INF = -math.inf


def logsumexp(x: Any, axis: int | None = None) -> Any:
    x = np.asarray(x, dtype=float)
    if x.size == 0:
        return NEG_INF
    m = np.max(x, axis=axis, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    with np.errstate(divide="ignore", under="ignore"):
        out = np.log(np.sum(np.exp(x - m), axis=axis, keepdims=True)) + m
    if axis is None:
        return float(out.reshape(-1)[0])
    return np.squeeze(out, axis=axis)


def entropy(p: Sequence[float]) -> float:
    p = np.asarray(p, dtype=float)
    nz = p[p > 0]
    return float(-(nz * np.log(nz)).sum())


def _num(x: Any) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0.0
    return v if math.isfinite(v) and v > 0 else 0.0


def floored(probs: Mapping[str, Any], keys: Sequence[str], floor: float = FLOOR) -> np.ndarray:
    p = np.maximum(np.array([_num(probs.get(k)) for k in keys], dtype=float), floor)
    return p / p.sum()


def noul_probability(answer: Mapping[str, Any], floor: float = FLOOR) -> float:
    y = min(1.0, max(0.0, float(answer["noul"])))
    yes, no = max(y, floor), max(1.0 - y, floor)
    return yes / (yes + no)


def critique_likelihood(pi: Sequence[float]) -> np.ndarray:
    pi = np.asarray(pi, dtype=float)
    na, vals = float(pi[-1]), pi[:-1]
    return na + (1.0 - na) * vals / vals.sum()


OBS_MODELS = ("flat", "explicit", "explicit_reject", "two_stage", "confusion")
REJECT_MODELS = ("explicit_reject", "two_stage", "confusion")
REJECTS_CURRENT = "rejects_current"


@dataclass(frozen=True)
class ObsParams:
    rho_plus: float = 0.5
    rho_minus: float = 0.5
    alpha: float = 1.0
    reject_wrong: float = 0.0
    reject_right: float = 0.0
    hit_wrong: float = 0.0
    false_approval: float = 0.0

    def __post_init__(self) -> None:
        for k in ("rho_plus", "rho_minus", "alpha", "reject_wrong", "reject_right", "hit_wrong", "false_approval"):
            v = getattr(self, k)
            if not (isinstance(v, (int, float)) and 0.0 <= float(v) <= 1.0):
                raise ValueError(f"{k} = {v!r} is not in [0, 1]")
        if float(self.alpha) + float(self.reject_right) > 1.0 + 1e-12:
            raise ValueError(f"alpha + reject_right = {self.alpha + self.reject_right} > 1")
        if float(self.hit_wrong) + float(self.false_approval) + float(self.reject_wrong) > 1.0 + 1e-12:
            raise ValueError(f"hit_wrong + false_approval + reject_wrong = "
                             f"{self.hit_wrong + self.false_approval + self.reject_wrong} > 1")


def observation_matrix(n: int, shown: int, obs: ObsParams, with_reject: bool = False) -> np.ndarray:
    if not 0 <= shown < n:
        raise ValueError(f"shown value {shown} outside 0..{n - 1}")
    rw = float(obs.reject_wrong) if with_reject else 0.0
    rr = float(obs.reject_right) if with_reject else 0.0
    al = float(obs.alpha)
    rho = np.full(n, float(obs.rho_minus))
    rho[shown] = float(obs.rho_plus)
    hit = np.full(n, al * (1.0 - rw))
    hit[shown] = al
    other = np.full(n, (1.0 - rw) * (1.0 - al))
    other[shown] = max(0.0, 1.0 - al - rr)
    P = np.empty((n, n + 2 if with_reject else n + 1))
    P[:, :n] = (rho * other / (n - 1))[:, None]
    P[np.arange(n), np.arange(n)] = rho * hit
    P[:, n] = 1.0 - rho
    if with_reject:
        rej = np.full(n, rw)
        rej[shown] = rr
        P[:, n + 1] = rho * rej
    return P


def confusion_matrix(n: int, shown: int, obs: ObsParams) -> np.ndarray:
    if not 0 <= shown < n:
        raise ValueError(f"shown value {shown} outside 0..{n - 1}")
    rp, rm = float(obs.rho_plus), float(obs.rho_minus)
    al, rr = float(obs.alpha), float(obs.reject_right)
    be, ph, rw = float(obs.hit_wrong), float(obs.false_approval), float(obs.reject_wrong)
    rest = max(0.0, 1.0 - be - ph - rw)
    if n == 2:
        t = be + ph + rw
        be, ph, rw, rest = (be / t, ph / t, rw / t, 0.0) if t > 0 else (1.0, 0.0, 0.0, 0.0)
    P = np.zeros((n, n + 2))
    P[:, :n] = rm * rest / max(1, n - 2)
    P[:, shown] = rm * ph
    P[np.arange(n), np.arange(n)] = rm * be
    P[:, n] = 1.0 - rm
    P[:, n + 1] = rm * rw
    P[shown, :n] = rp * max(0.0, 1.0 - al - rr) / (n - 1)
    P[shown, shown] = rp * al
    P[shown, n] = 1.0 - rp
    P[shown, n + 1] = rp * rr
    return P


def explicit_likelihood(pi: Sequence[float], shown: int, obs: ObsParams) -> np.ndarray:
    pi = np.asarray(pi, dtype=float)
    return observation_matrix(len(pi) - 1, shown, obs) @ pi


def reading_has_reject(pi: Sequence[float], n: int) -> bool:
    m = len(pi)
    if m not in (n + 1, n + 2):
        raise ValueError(f"a reading of an attribute with {n} values has {n + 1} or {n + 2} entries, not {m}")
    return m == n + 2


def fold_reject(pi: Sequence[float], n: int) -> np.ndarray:
    pi = np.asarray(pi, dtype=float)
    if not reading_has_reject(pi, n):
        return pi
    return np.concatenate([pi[:n], [pi[n] + pi[n + 1]]])


def reject_likelihood(pi: Sequence[float], shown: int, obs: ObsParams, n: int | None = None) -> np.ndarray:
    pi = np.asarray(pi, dtype=float)
    n = len(pi) - 2 if n is None else int(n)
    if not reading_has_reject(pi, n):
        pi = np.concatenate([pi, [0.0]])
    return observation_matrix(n, int(shown), obs, with_reject=True) @ pi


def model_matrix(obs_model: str, n: int, shown: int, obs: ObsParams) -> np.ndarray:
    if obs_model == "confusion":
        return confusion_matrix(n, shown, obs)
    if obs_model == "explicit":
        return np.concatenate([observation_matrix(n, shown, obs), np.zeros((n, 1))], axis=1)
    if obs_model in REJECT_MODELS:
        return observation_matrix(n, shown, obs, with_reject=True)
    raise ValueError(f"obs_model {obs_model!r} has no observation matrix")


def critique_loglik(pi: Sequence[float], shown: int | None = None, obs_model: str = "flat",
                    obs: ObsParams | None = None, n: int | None = None,
                    percept: Sequence[float] | None = None) -> np.ndarray:
    pi = np.asarray(pi, dtype=float)
    n = len(pi) - 1 if n is None else int(n)
    if obs_model not in OBS_MODELS:
        raise ValueError(f"obs_model {obs_model!r} not in {OBS_MODELS}")
    if obs_model == "flat":
        if percept is not None:
            raise ValueError("the flat observation model has no shown value to replace by a perception reading")
        return np.log(critique_likelihood(fold_reject(pi, n)))
    obs = obs if obs is not None else ObsParams()
    if percept is not None:
        q = np.asarray(percept, dtype=float)
        if q.shape != (n,):
            raise ValueError(f"perception reading of shape {q.shape}, expected ({n},)")
        if obs_model == "explicit":
            pi = np.concatenate([fold_reject(pi, n), [0.0]])
        elif not reading_has_reject(pi, n):
            pi = np.concatenate([pi, [0.0]])
        lik = sum(float(q[p]) * (model_matrix(obs_model, n, p, obs) @ pi) for p in range(n) if q[p] > 0)
        with np.errstate(divide="ignore"):
            return np.log(lik)
    if shown is None:
        raise ValueError(f"the {obs_model} observation model needs the shown value")
    with np.errstate(divide="ignore"):
        if obs_model == "explicit":
            return np.log(explicit_likelihood(fold_reject(pi, n), int(shown), obs))
        if obs_model == "confusion":
            if not reading_has_reject(pi, n):
                pi = np.concatenate([pi, [0.0]])
            return np.log(confusion_matrix(n, int(shown), obs) @ pi)
        return np.log(reject_likelihood(pi, int(shown), obs, n))


def temper(logp: Sequence[float], tau: float = 1.0) -> np.ndarray:
    if not tau > 0:
        raise ValueError(f"temperature {tau!r} must be > 0")
    x = np.asarray(logp, dtype=float) / float(tau)
    return x - logsumexp(x)


def score_loglik(z: float, M: int, sigmas: Sequence[float] = SIGMAS, a: float = 1.0, b: float = 9.0) -> np.ndarray:
    m = np.arange(M + 1, dtype=float)
    mu = a + b * m / M
    comps = np.stack([-0.5 * ((z - mu) / s) ** 2 - math.log(s * math.sqrt(2.0 * math.pi)) for s in sigmas])
    return logsumexp(comps, axis=0) - math.log(len(sigmas))


def indefinite(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def room_article(template: str, room: str) -> str:
    if indefinite(room) == "a":
        return template
    return re.sub(r"\b([Aa]) (?=\{room\})", r"\1n ", template)


PRIOR_QUESTION ="Which {attr} would this user most likely want for their {room}?"
PRIOR_CONTEXT = ("`query` is the user's request for the room and `persona` describes the user. Use both, "
                 "including preferences that the user implies without stating them.")
CRIT_QUESTION = "Which {attr} does the user want, according to `critique`?"
CRIT_CONTEXT = ("The user was shown a {room} designed with the choices in `shown_plan` and wrote `critique` "
                "about it. If the user praises the current {attr} or wants to keep it, choose the current "
                "option. If the user rejects the current {attr} without naming a replacement, choose the "
                "option that best fits what the user says.")
CRIT_NA = "`critique` says nothing about the {attr}, directly or indirectly."

CRIT_CONTEXT_REJECT = ("The user was shown a {room} designed with the choices in `shown_plan` and wrote "
                       "`critique` about it. If the user praises the current {attr} or wants to keep it, choose "
                       "the current option. If the user names or describes the {attr} they want, choose that "
                       "option. If the user rejects the current {attr} without naming or describing what they "
                       "want instead, choose `rejects_current`; a complaint such as 'too dark' counts as such a "
                       "rejection unless it points to exactly one option.")
CRIT_REJECT = ("`critique` rejects the current {attr} but does not name or describe the {attr} the user "
               "wants instead.")


MENTION_QUESTION = "Does `critique` say anything about the {attr} of the shown {room}?"
MENTION_CONTEXT = ("The user was shown a {room} designed with the choices in `shown_plan` and wrote `critique` "
                   "about it. The current {attr} is given in `current`. Answer yes if `critique` praises or "
                   "criticises the {attr}, asks to keep or change it, names or describes the {attr} the user "
                   "wants, or says in which direction it should change (for example 'too dark' or 'too busy' "
                   "when this refers to the {attr}). Answer no if `critique` talks only about other parts of the "
                   "design or about the room as a whole.")
MENTION_TRUE = "`critique` says something about the {attr}: praise, a complaint, a request or a direction."
MENTION_FALSE = "`critique` says nothing about the {attr}."
CONTENT_QUESTION = "Which {attr} does the user want, according to `critique`?"
CONTENT_CONTEXT = ("The user was shown a {room} designed with the choices in `shown_plan` and wrote `critique` "
                   "about it. Assume that `critique` refers to the {attr}. If the user praises the current {attr} "
                   "or wants to keep it, choose the current option. If the user names or describes the {attr} "
                   "they want, choose that option. If the user complains about the current {attr} in a way that "
                   "points in a direction (for example 'too dark', 'too busy' or 'feels cold'), choose the option "
                   "that best fits the stated direction, judged by the option descriptions (for 'too dark', a "
                   "lighter option). Choose `rejects_current` only when the user rejects the current {attr} and "
                   "gives no hint of what they want instead.")
CONTENT_PERSONA = (" `persona` describes the user; use it only to choose among options that fit `critique` "
                   "equally well.")
CONTENT_REJECT = "`critique` rejects the current {attr} and gives no hint of what the user wants instead."


RENDER_KEY = "renders_seen_by_user"
RENDER_VIEWS = (("cutaway", "cutaway_view"), ("eye_A", "eye_level_view"))
RENDER_VIEW_TEXT = ("`{key}` holds renders of one {room}: `cutaway_view` shows the room from above with the near "
                    "walls removed, `eye_level_view` shows it from inside at eye level.")
PERCEPT_QUESTION = "Which option best describes the {attr} of the {room} in the renders?"
PERCEPT_CONTEXT = " Judge only from what the images show."
MENTION_QUESTION_R = "Does `critique` say anything about the {attr} of the {room} in the renders?"
MENTION_CONTEXT_R = ("The user looked at the {room} in `{key}` and wrote `critique` about it. Answer yes if "
                     "`critique` praises or criticises the {attr} visible in the renders, asks to keep or change it, "
                     "names or describes the {attr} the user wants, or says in which direction it should change "
                     "(for example 'too dark' or 'too busy' when this refers to the {attr}). Answer no if "
                     "`critique` talks only about other parts of the design or about the room as a whole.")
CONTENT_CONTEXT_R = ("The user looked at the {room} in `{key}` and wrote `critique` about it. Assume that "
                     "`critique` refers to the {attr}. If the user praises the {attr} they see or wants to keep "
                     "it, choose the option that best describes the {attr} visible in the renders. If the user "
                     "names or describes the {attr} they want, choose that option. If the user complains about "
                     "the {attr} in a way that points in a direction (for example 'too dark', 'too busy' or "
                     "'feels cold'), choose the option that best fits the stated direction, judged by the option "
                     "descriptions and starting from what the renders show. Choose `rejects_current` only when "
                     "the user rejects the {attr} they see and gives no hint of what they want instead.")
CONTENT_REJECT_R = "`critique` rejects the {attr} the user sees and gives no hint of what the user wants instead."


CONTENT_REPLACE_R = (" If the user rejects or criticises the {attr} they see without naming or describing the {attr} "
                     "they want instead, choose the option this user would most likely want instead, judged from "
                     "`query` and `persona`; do not choose the option visible in the renders in that case.")
CRIT_QUESTIONS = ("v2", "reject", "two_stage", "render")


def prior_request(task: Task) -> tuple[dict[str, Any], dict[str, Any]]:
    s = task.schema
    state = {"room_type": s.room_label, "query": task.query, "persona": dict(task.persona)}
    qs: dict[str, Any] = {}
    for a in s.attributes:
        qs[f"prior:{a.name}"] = {
            "type": "choice",
            "instructions": {"question": PRIOR_QUESTION.format(attr=a.label, room=s.room_label),
                             "context": PRIOR_CONTEXT},
            "criteria": {v: a.description(i) for i, v in enumerate(a.values)}}
    return state, qs


def parse_prior(schema: Schema, answers: Mapping[str, Any], floor: float = FLOOR) -> list[np.ndarray]:
    return [np.log(floored(answers[f"prior:{a.name}"].get("probabilities") or {}, a.values, floor))
            for a in schema.attributes]


STATED_WORDINGS = ("plain", "strict", "options")
STATED_PLAIN = "Do `query` or `persona` state, or clearly imply, which {attr} the user wants for their {room}?"
STATED_QUESTION = "Do `query` or `persona` state which {attr} the user wants for their {room}?"
STATED_CONTEXT = ("`query` is the user's request for the room and `persona` describes the user. Answer yes if the "
                  "user's own words name or describe the {attr} they want, or ask for something that only one kind "
                  "of {attr} would give. Answer no if the words do not talk about the {attr}, even when the user's "
                  "personality, lifestyle or wishes for other parts of the room make some {attr} a likely guess.")
STATED_TRUE = "The user's words say which {attr} they want."
STATED_FALSE = "The user's words do not say which {attr} they want; it could only be guessed from other information."
STATED_QUESTION_OPT = ("Do `query` or `persona` say which of the options in `options` the user wants for the {attr} "
                       "of their {room}?")
STATED_CONTEXT_OPT = ("`query` is the user's request for the room and `persona` describes the user. Answer yes if the "
                      "user's own words describe one of the options or ask for something that only that option "
                      "gives, also when they use other words than the option text. Answer no if the words describe "
                      "none of the options, even when the user's personality, lifestyle or wishes for other parts of "
                      "the room make one option a likely guess.")
STATED_TRUE_OPT = "The user's words point to one of the options for the {attr}."
STATED_FALSE_OPT = "The user's words point to none of the options for the {attr}; a choice could only be guessed."
STATED_MODES = ("off", "mix", "hard")


def stated_request(task: Task, wording: str = "strict") -> tuple[dict[str, Any], dict[str, Any]]:
    if wording not in STATED_WORDINGS:
        raise ValueError(f"wording {wording!r} not in {STATED_WORDINGS}")
    s = task.schema
    state = {"room_type": s.room_label, "query": task.query, "persona": dict(task.persona)}
    qs: dict[str, Any] = {}
    for a in s.attributes:
        f = {"attr": a.label, "room": s.room_label}
        if wording == "plain":
            q: dict[str, Any] = {"type": "noul", "instructions": STATED_PLAIN.format(**f)}
        elif wording == "strict":
            q = {"type": "noul",
                 "instructions": {"question": STATED_QUESTION.format(**f), "context": STATED_CONTEXT.format(**f)},
                 "criteria": {"true": STATED_TRUE.format(**f), "false": STATED_FALSE.format(**f)}}
        else:
            q = {"type": "noul",
                 "instructions": {"question": STATED_QUESTION_OPT.format(**f),
                                  "options": {v: a.description(i) or v for i, v in enumerate(a.values)},
                                  "context": STATED_CONTEXT_OPT.format(**f)},
                 "criteria": {"true": STATED_TRUE_OPT.format(**f), "false": STATED_FALSE_OPT.format(**f)}}
        qs[f"stated:{a.name}"] = q
    return state, qs


def parse_stated(schema: Schema, answers: Mapping[str, Any], floor: float = FLOOR) -> np.ndarray:
    return np.array([noul_probability(answers[f"stated:{a.name}"], floor) for a in schema.attributes])


def calibrate_stated(s: Sequence[float], calib: Sequence[float] = (0.0, 1.0)) -> np.ndarray:
    c0, c1 = (float(c) for c in calib)
    p = np.clip(np.asarray(s, dtype=float), 1e-6, 1.0 - 1e-6)
    return 1.0 / (1.0 + np.exp(-(c0 + c1 * np.log(p / (1.0 - p)))))


def power_prior(logp: Sequence[float], beta: float) -> np.ndarray:
    if not beta >= 0 or not math.isfinite(beta):
        raise ValueError(f"inverse temperature {beta!r} must be finite and >= 0")
    x = float(beta) * np.asarray(logp, dtype=float)
    return x - logsumexp(x)


def stated_prior(logpi: Sequence[Sequence[float]], stated: Sequence[float], mode: str = "mix",
                 stated_beta: float = 1.0, unstated_beta: float = 0.0, threshold: float = 0.5,
                 logpi_unstated: Sequence[Sequence[float]] | None = None) -> list[np.ndarray]:
    if mode not in ("mix", "hard"):
        raise ValueError(f"mode {mode!r} not in ('mix', 'hard')")
    if len(stated) != len(logpi):
        raise ValueError("one stated probability per attribute is needed")
    if logpi_unstated is not None and [len(x) for x in logpi_unstated] != [len(x) for x in logpi]:
        raise ValueError("logpi_unstated needs one distribution per attribute over the same values")
    out = []
    for i, (lp, s) in enumerate(zip(logpi, stated)):
        ls = power_prior(lp, stated_beta)
        lu = power_prior(lp if logpi_unstated is None else logpi_unstated[i], unstated_beta)
        if mode == "hard":
            out.append(ls if float(s) >= threshold else lu)
        else:
            s = min(1.0, max(0.0, float(s)))
            out.append(np.log(s * np.exp(ls) + (1.0 - s) * np.exp(lu)))
    return out


def critique_request(schema: Schema, shown: Plan, critique: str, reject_option: bool = False
                     ) -> tuple[dict[str, Any], dict[str, Any]]:
    state = {"room_type": schema.room_label, "shown_plan": schema.plan_labels(shown), "critique": critique}
    qs: dict[str, Any] = {}
    for a in schema.attributes:
        for special in (NOT_ADDRESSED, REJECTS_CURRENT):
            if special in a.values:
                raise ValueError(f"attribute {a.name!r} has a value named {special!r}")
        crit: dict[str, Any] = {v: a.description(i) for i, v in enumerate(a.values)}
        crit[NOT_ADDRESSED] = CRIT_NA.format(attr=a.label)
        ctx = CRIT_CONTEXT
        if reject_option:
            crit[REJECTS_CURRENT] = CRIT_REJECT.format(attr=a.label)
            ctx = CRIT_CONTEXT_REJECT
        qs[f"crit:{a.name}"] = {
            "type": "choice",
            "instructions": {"question": CRIT_QUESTION.format(attr=a.label),
                             "context": room_article(ctx, schema.room_label).format(room=schema.room_label, attr=a.label)},
            "criteria": crit}
    return state, qs


def critique_request_two_stage(schema: Schema, shown: Plan, critique: str,
                               persona: Mapping[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    state = {"room_type": schema.room_label, "shown_plan": schema.plan_labels(shown), "critique": critique}
    schema.check(shown)
    qs: dict[str, Any] = {}
    for a, v in zip(schema.attributes, shown):
        for special in (NOT_ADDRESSED, REJECTS_CURRENT):
            if special in a.values:
                raise ValueError(f"attribute {a.name!r} has a value named {special!r}")
        d = a.description(int(v))
        cur = a.values[int(v)] if not d else f"{a.values[int(v)]}: {d}"
        qs[f"ment:{a.name}"] = {
            "type": "noul",
            "instructions": {"question": MENTION_QUESTION.format(attr=a.label, room=schema.room_label),
                             "context": room_article(MENTION_CONTEXT, schema.room_label).format(attr=a.label,
                                                                                                room=schema.room_label),
                             "current": cur},
            "criteria": {"true": MENTION_TRUE.format(attr=a.label), "false": MENTION_FALSE.format(attr=a.label)}}
    for a in schema.attributes:
        crit: dict[str, Any] = {x: a.description(i) for i, x in enumerate(a.values)}
        crit[REJECTS_CURRENT] = CONTENT_REJECT.format(attr=a.label)
        ctx = room_article(CONTENT_CONTEXT, schema.room_label).format(room=schema.room_label, attr=a.label)
        ins: dict[str, Any] = {"question": CONTENT_QUESTION.format(attr=a.label), "context": ctx}
        if persona is not None:
            ins["context"] = ctx + CONTENT_PERSONA
            ins["persona"] = dict(persona)
        qs[f"crit:{a.name}"] = {"type": "choice", "instructions": ins, "criteria": crit}
    return state, qs


def render_state(schema: Schema, refs: Mapping[str, str]) -> dict[str, Any]:
    views = {key: refs[v] for v, key in RENDER_VIEWS if v in refs}
    if not views:
        raise ValueError(f"no render among {[v for v, _ in RENDER_VIEWS]}; got {sorted(refs)}")
    return {"room_type": schema.room_label, RENDER_KEY: views}


def perception_request(schema: Schema, refs: Mapping[str, str]) -> tuple[dict[str, Any], dict[str, Any]]:
    state = render_state(schema, refs)
    ctx = RENDER_VIEW_TEXT.format(key=RENDER_KEY, room=schema.room_label) + PERCEPT_CONTEXT
    qs = {f"perc:{a.name}": {
        "type": "choice",
        "instructions": {"question": PERCEPT_QUESTION.format(attr=a.label, room=schema.room_label), "context": ctx},
        "criteria": {v: a.description(i) for i, v in enumerate(a.values)}} for a in schema.attributes}
    return state, qs


def parse_perception(schema: Schema, answers: Mapping[str, Any], floor: float = FLOOR) -> tuple[np.ndarray, ...]:
    return tuple(floored(answers[f"perc:{a.name}"].get("probabilities") or {}, a.values, floor)
                 for a in schema.attributes)


def critique_request_render(schema: Schema, refs: Mapping[str, str], critique: str,
                            persona: Mapping[str, Any] | None = None, *, replacement: bool = False,
                            query: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    if replacement and (persona is None or query is None):
        raise ValueError("the replacement variant needs the persona and the query")
    state = {**render_state(schema, refs), "critique": critique}
    qs: dict[str, Any] = {}
    fmt = {"room": schema.room_label, "key": RENDER_KEY}
    for a in schema.attributes:
        for special in (NOT_ADDRESSED, REJECTS_CURRENT):
            if special in a.values:
                raise ValueError(f"attribute {a.name!r} has a value named {special!r}")
        qs[f"ment:{a.name}"] = {
            "type": "noul",
            "instructions": {"question": MENTION_QUESTION_R.format(attr=a.label, **fmt),
                             "context": MENTION_CONTEXT_R.format(attr=a.label, **fmt)},
            "criteria": {"true": MENTION_TRUE.format(attr=a.label), "false": MENTION_FALSE.format(attr=a.label)}}
    for a in schema.attributes:
        crit: dict[str, Any] = {x: a.description(i) for i, x in enumerate(a.values)}
        ctx = CONTENT_CONTEXT_R.format(attr=a.label, **fmt)
        if replacement:
            ctx = ctx.split(" Choose `rejects_current`")[0] + CONTENT_REPLACE_R.format(attr=a.label)
        else:
            crit[REJECTS_CURRENT] = CONTENT_REJECT_R.format(attr=a.label)
        ins: dict[str, Any] = {"question": CONTENT_QUESTION.format(attr=a.label), "context": ctx}
        if replacement:
            ins["query"] = query
            ins["persona"] = dict(persona)
        elif persona is not None:
            ins["context"] = ctx + CONTENT_PERSONA
            ins["persona"] = dict(persona)
        qs[f"crit:{a.name}"] = {"type": "choice", "instructions": ins, "criteria": crit}
    return state, qs


def two_stage_reading(mention: float, content: Sequence[float]) -> np.ndarray:
    pc = np.asarray(content, dtype=float)
    mu = float(mention)
    return np.concatenate([mu * pc[:-1], [1.0 - mu], [mu * pc[-1]]])


def critique_keys(values: Sequence[str], reject_option: bool = False) -> tuple[str, ...]:
    return (*values, NOT_ADDRESSED, REJECTS_CURRENT) if reject_option else (*values, NOT_ADDRESSED)


@dataclass(frozen=True)
class CritiqueEvidence:
    pi: tuple[np.ndarray, ...]
    loglik: tuple[np.ndarray, ...]
    mention: tuple[float, ...] | None = None
    content: tuple[np.ndarray, ...] | None = None
    percept: tuple[np.ndarray, ...] | None = None


def parse_critique(schema: Schema, answers: Mapping[str, Any], floor: float = FLOOR, *,
                   shown: Plan | None = None, obs_model: str = "flat",
                   obs: ObsParams | None = None, reject_option: bool = False) -> CritiqueEvidence:
    pis, lls = [], []
    for i, a in enumerate(schema.attributes):
        pi = floored(answers[f"crit:{a.name}"].get("probabilities") or {}, critique_keys(a.values, reject_option),
                     floor)
        pis.append(pi)
        lls.append(critique_loglik(pi, None if shown is None else int(shown[i]), obs_model, obs, n=len(a.values)))
    return CritiqueEvidence(tuple(pis), tuple(lls))


def parse_critique_two_stage(schema: Schema, answers: Mapping[str, Any], floor: float = FLOOR, *,
                             shown: Plan | None = None, obs_model: str = "two_stage",
                             obs: ObsParams | None = None) -> CritiqueEvidence:
    pis, lls, mus, pcs = [], [], [], []
    for i, a in enumerate(schema.attributes):
        mu = noul_probability(answers[f"ment:{a.name}"], floor)
        pc = floored(answers[f"crit:{a.name}"].get("probabilities") or {}, (*a.values, REJECTS_CURRENT), floor)
        pi = two_stage_reading(mu, pc)
        mus.append(mu)
        pcs.append(pc)
        pis.append(pi)
        lls.append(critique_loglik(pi, None if shown is None else int(shown[i]), obs_model, obs, n=len(a.values)))
    return CritiqueEvidence(tuple(pis), tuple(lls), tuple(mus), tuple(pcs))


def parse_critique_render(schema: Schema, answers: Mapping[str, Any], percept: Sequence[np.ndarray] | None,
                          floor: float = FLOOR, *, shown: Plan | None = None, obs_model: str = "confusion",
                          obs: ObsParams | None = None) -> CritiqueEvidence:
    pis, lls, mus, pcs = [], [], [], []
    for i, a in enumerate(schema.attributes):
        mu = noul_probability(answers[f"ment:{a.name}"], floor)
        pc = floored(answers[f"crit:{a.name}"].get("probabilities") or {}, (*a.values, REJECTS_CURRENT), floor)
        pi = two_stage_reading(mu, pc)
        mus.append(mu)
        pcs.append(pc)
        pis.append(pi)
        lls.append(critique_loglik(pi, None if shown is None else int(shown[i]), obs_model, obs, n=len(a.values),
                                   percept=None if percept is None else percept[i]))
    return CritiqueEvidence(tuple(pis), tuple(lls), tuple(mus), tuple(pcs),
                            None if percept is None else tuple(np.asarray(q, dtype=float) for q in percept))


@dataclass(frozen=True)
class Evidence:
    shown: Plan
    score: float | None = None
    crit_loglik: tuple[np.ndarray, ...] | None = None


class Belief:

    def __init__(self, sizes: Sequence[int], prior_logp: Sequence[Sequence[float]],
                 evidence: Sequence[Evidence] = (), *, use_critique: bool = True, use_score: bool = True,
                 sigmas: Sequence[float] = SIGMAS, score_a: float = 1.0, score_b: float = 9.0):
        self.sizes = tuple(int(n) for n in sizes)
        self.M = len(self.sizes)
        if len(prior_logp) != self.M:
            raise ValueError("one prior vector per attribute is needed")
        unary = []
        for a, n in enumerate(self.sizes):
            u = np.array(prior_logp[a], dtype=float)
            if u.shape != (n,):
                raise ValueError(f"prior of attribute {a} has shape {u.shape}, expected ({n},)")
            unary.append(u)
        self.shown: list[Plan] = []
        self.scores: list[float] = []
        self.score_tables: list[np.ndarray] = []
        for ev in evidence:
            if len(ev.shown) != self.M:
                raise ValueError("shown plan length differs from the schema")
            if use_critique and ev.crit_loglik is not None:
                for a in range(self.M):
                    unary[a] = unary[a] + np.asarray(ev.crit_loglik[a], dtype=float)
            if use_score and ev.score is not None:
                self.shown.append(tuple(int(v) for v in ev.shown))
                self.scores.append(float(ev.score))
                self.score_tables.append(score_loglik(float(ev.score), self.M, sigmas, score_a, score_b))
        self.unary = unary
        k = len(self.shown)
        self._inc = [np.array([[int(v == s[a]) for s in self.shown] for v in range(n)],
                              dtype=np.int64).reshape(n, k) for a, n in enumerate(self.sizes)]

    @property
    def k(self) -> int:
        return len(self.shown)

    def increments(self, a: int) -> np.ndarray:
        return self._inc[a]

    def counts(self, plan: Sequence[int]) -> tuple[int, ...]:
        return tuple(sum(int(plan[a] == s[a]) for a in range(self.M)) for s in self.shown)

    def log_d(self, plan: Sequence[int]) -> float:
        val = sum(float(self.unary[a][int(v)]) for a, v in enumerate(plan))
        for t, m in zip(self.score_tables, self.counts(plan)):
            val += float(t[m])
        return val

    def final_table(self) -> np.ndarray:
        out = np.zeros((self.M + 1,) * self.k)
        for j, t in enumerate(self.score_tables):
            idx: list[Any] = [None] * self.k
            idx[j] = slice(None)
            out = out + t[tuple(idx)]
        return out

    def dp(self, order: Sequence[int] | None = None) -> DP:
        return DP(self, order)

    def marginals(self) -> list[np.ndarray]:
        return self.dp().marginals()


def _shift_minus(t: np.ndarray, e: tuple[int, ...]) -> np.ndarray:
    if not any(e):
        return t
    r = np.full(t.shape, NEG_INF)
    r[tuple(slice(0, n - d) for n, d in zip(t.shape, e))] = t[tuple(slice(d, n) for n, d in zip(t.shape, e))]
    return r


def _shift_plus(t: np.ndarray, e: tuple[int, ...]) -> np.ndarray:
    if not any(e):
        return t
    r = np.full(t.shape, NEG_INF)
    r[tuple(slice(d, n) for n, d in zip(t.shape, e))] = t[tuple(slice(0, n - d) for n, d in zip(t.shape, e))]
    return r


class DP:

    def __init__(self, belief: Belief, order: Sequence[int] | None = None):
        b = self.belief = belief
        self.order = tuple(range(b.M)) if order is None else tuple(int(a) for a in order)
        if sorted(self.order) != list(range(b.M)):
            raise ValueError("order must be a permutation of the attributes")
        self.final = b.final_table()
        self.zero = (0,) * b.k

        self.groups: list[list[tuple[tuple[int, ...], np.ndarray]]] = []
        for a in self.order:
            inc = b.increments(a)
            g: dict[tuple[int, ...], list[int]] = {}
            for v in range(b.sizes[a]):
                g.setdefault(tuple(int(x) for x in inc[v]), []).append(v)
            self.groups.append([(e, np.array(vs, dtype=np.int64)) for e, vs in g.items()])
        self.hmax: list[np.ndarray] = [self.final] * (b.M + 1)
        for i in range(b.M - 1, -1, -1):
            u = b.unary[self.order[i]]
            acc = np.full(self.final.shape, NEG_INF)
            for e, vs in self.groups[i]:
                acc = np.maximum(acc, float(u[vs].max()) + _shift_minus(self.hmax[i + 1], e))
            self.hmax[i] = acc
        self._alpha: list[np.ndarray] | None = None
        self._beta: list[np.ndarray] | None = None
        self._log_z = NEG_INF

    def h(self, i: int, m: Sequence[int]) -> float:
        return float(self.hmax[i][tuple(m)])

    @property
    def max_log_d(self) -> float:
        return float(self.hmax[0][self.zero])

    def map_plan(self, rng: np.random.Generator | None = None) -> Plan:
        b = self.belief
        m = self.zero
        plan = [0] * b.M
        for i, a in enumerate(self.order):
            u, inc, nxt = b.unary[a], b.increments(a), self.hmax[i + 1]
            ms = [tuple(x + int(y) for x, y in zip(m, inc[v])) for v in range(b.sizes[a])]
            vals = np.array([float(u[v]) + float(nxt[ms[v]]) for v in range(b.sizes[a])])
            v = _argmax_tie(vals, rng)
            plan[a], m = v, ms[v]
        return tuple(plan)

    def sample(self, n: int, rng: np.random.Generator) -> np.ndarray:
        self._sum_tables()
        assert self._alpha is not None
        b = self.belief
        k = b.k
        lw = np.asarray(self._alpha[b.M] + self.final, dtype=float).reshape(-1)
        p = np.exp(lw - logsumexp(lw))
        cells = _sample_rows(np.broadcast_to(p, (n, p.size)), rng)
        m = np.stack(np.unravel_index(cells, self.final.shape), axis=1) if k else np.zeros((n, 0), np.int64)
        plans = np.zeros((n, b.M), dtype=np.int64)
        for i in range(b.M - 1, -1, -1):
            a = self.order[i]
            u, inc, al = b.unary[a], b.increments(a), self._alpha[i]
            prev = m[:, None, :] - inc[None, :, :]
            if k:
                ok = (prev >= 0).all(axis=2)
                la = al[tuple(np.clip(prev[..., j], 0, None) for j in range(k))]
                la = np.where(ok, la, NEG_INF)
            else:
                la = np.full((n, b.sizes[a]), float(al))
            logits = u[None, :] + la
            mx = logits.max(axis=1, keepdims=True)
            w = np.exp(logits - mx)
            v = _sample_rows(w / w.sum(axis=1, keepdims=True), rng)
            plans[:, a] = v
            m = m - inc[v]
        return plans

    def _sum_tables(self) -> None:
        if self._alpha is not None:
            return
        b = self.belief
        shape = self.final.shape
        a0 = np.full(shape, NEG_INF)
        a0[self.zero] = 0.0
        alpha = [a0]
        for i in range(b.M):
            u = b.unary[self.order[i]]
            acc = np.full(shape, NEG_INF)
            for e, vs in self.groups[i]:
                acc = np.logaddexp(acc, logsumexp(u[vs]) + _shift_plus(alpha[i], e))
            alpha.append(acc)
        beta: list[np.ndarray] = [self.final] * (b.M + 1)
        for i in range(b.M - 1, -1, -1):
            u = b.unary[self.order[i]]
            acc = np.full(shape, NEG_INF)
            for e, vs in self.groups[i]:
                acc = np.logaddexp(acc, logsumexp(u[vs]) + _shift_minus(beta[i + 1], e))
            beta[i] = acc
        self._alpha, self._beta = alpha, beta
        self._log_z = logsumexp(alpha[b.M] + self.final)

    @property
    def log_z(self) -> float:
        self._sum_tables()
        return self._log_z

    def marginals(self) -> list[np.ndarray]:
        self._sum_tables()
        assert self._alpha is not None and self._beta is not None
        b = self.belief
        out: list[np.ndarray] = [np.zeros(0)] * b.M
        for i, a in enumerate(self.order):
            u = b.unary[a]
            p = np.zeros(b.sizes[a])
            for e, vs in self.groups[i]:
                s = logsumexp(self._alpha[i] + _shift_minus(self._beta[i + 1], e))
                p[vs] = np.exp(u[vs] + s - self._log_z)
            out[a] = p
        return out


def log_partition(belief: Belief) -> float:
    b = belief
    final = b.final_table()
    zero = (0,) * b.k
    alpha = np.full(final.shape, NEG_INF)
    alpha[zero] = 0.0
    for a in range(b.M):
        inc, u = b.increments(a), b.unary[a]
        g: dict[tuple[int, ...], list[int]] = {}
        for v, row in enumerate(inc.tolist()):
            g.setdefault(tuple(row), []).append(v)
        acc = None
        for e, vs in g.items():
            t = float(np.logaddexp.reduce(u[vs])) + _shift_plus(alpha, e)
            acc = t if acc is None else np.logaddexp(acc, t)
        alpha = acc
    return float(np.logaddexp.reduce(np.ravel(alpha + final)))


def _argmax_tie(vals: np.ndarray, rng: np.random.Generator | None, rtol: float = 1e-12) -> int:
    vals = np.asarray(vals, dtype=float)
    best = int(np.argmax(vals))
    if rng is None:
        return best
    top = vals[best]
    tied = np.flatnonzero(vals >= top - rtol * max(1.0, abs(top))) if np.isfinite(top) else np.array([best])
    return int(tied[rng.integers(len(tied))]) if len(tied) > 1 else best


def _sample_rows(p: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    c = np.cumsum(p, axis=1)
    u = rng.random(p.shape[0]) * c[:, -1]
    return np.minimum((c < u[:, None]).sum(axis=1), p.shape[1] - 1)


def greedy_plan(marginals: Sequence[np.ndarray], rng: np.random.Generator | None = None) -> Plan:
    return tuple(_argmax_tie(p, rng) for p in marginals)
