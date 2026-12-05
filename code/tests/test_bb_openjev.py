from __future__ import annotations

import gzip
import hashlib
import json
import math
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))

from ps2 import judges_backend as jb
from ps2.jev import JevReply, QuestionError

LET = jb.LETTERS
LID = {c: 1000 + i for i, c in enumerate(LET)}
PROBE = ([2, 50, 51, 101], ["<bos>", "model", "\n", "<channel|>"])
OPT = re.compile(r"^([A-Z])\. (.+?)(?::|$)", re.M)


def weight(key: str) -> float:
    return 0.05 + int(hashlib.sha256(key.encode()).hexdigest()[:6], 16) / 0xFFFFFF


class Fake:

    def __init__(self):
        self.chats: list[dict] = []
        self.tokenize_calls = 0
        self.bias = 1.0
        self.split_letter = None

    def answer(self, body: dict) -> dict:
        self.chats.append(body)
        user = body["messages"][-1]["content"]
        opts = OPT.findall(user.split("Options:\n", 1)[1])
        keys = {L: k for L, k in opts}
        if "noul_yes" in user:
            pass
        ws = {L: weight(k) * (self.bias if L == "A" else 1.0) for L, k in keys.items()}
        z = sum(ws.values())
        lps = {L: math.log(w / z) for L, w in ws.items()}
        if "logprob_token_ids" in body:
            ids = body["logprob_token_ids"]
            inv = {v: k for k, v in LID.items()}
            want = [inv[i] for i in ids]
            gen = max(want, key=lambda L: lps.get(L, -1e9))
            entries = [{"token": gen, "logprob": lps[gen]}] + [{"token": L, "logprob": lps.get(L, -30.0)}
                                                                for L in want if L != gen]
        else:
            gen = max(lps, key=lps.get)
            entries = [{"token": L, "logprob": lp} for L, lp in sorted(lps.items(), key=lambda x: -x[1])[:20]]
        return {"choices": [{"message": {"content": gen}, "logprobs": {"content": [
            {"token": gen, "logprob": lps[gen], "top_logprobs": entries}]}}],
                "usage": {"prompt_tokens": len(user) // 4, "completion_tokens": 1}}


@pytest.fixture()
def server():
    fake = Fake()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/tokenize":
                fake.tokenize_calls += 1
                if "messages" in body:
                    out = {"tokens": PROBE[0], "token_strs": PROBE[1], "count": 4}
                else:
                    t = body["prompt"]
                    if t == "<channel|>":
                        out = {"tokens": [101], "token_strs": ["<channel|>"]}
                    elif t == fake.split_letter:
                        out = {"tokens": [7, 8], "token_strs": ["x", "y"]}
                    elif t in LID:
                        out = {"tokens": [LID[t]], "token_strs": [t]}
                    else:
                        out = {"tokens": [9] * len(t), "token_strs": list(t)}
            elif self.path == "/detokenize":
                inv = {v: k for k, v in LID.items()}
                out = {"prompt": "".join(inv.get(i, "?") for i in body["tokens"])}
            elif self.path == "/v1/chat/completions":
                out = fake.answer(body)
            else:
                self.send_response(404)
                self.end_headers()
                return
            data = json.dumps(out).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", fake
    srv.shutdown()


def choice_q(n: int, prefix: str = "opt") -> dict:
    return {"type": "choice", "instructions": {"question": "Which option fits `x`?"},
            "criteria": {f"{prefix}{i:03d}": f"description {i}" for i in range(n)}}


def full_luce(q: dict) -> list[float]:
    ws = [weight(k) for k in q["criteria"]]
    z = sum(ws)
    return [w / z for w in ws]


def test_luce_fit_identity_and_recovery():
    w, steps, _ = jb.luce_fit(3, [[0, 1, 2]], [[0.2, 0.3, 0.5]])
    assert w == [0.2, 0.3, 0.5] and steps == 0
    true = [0.05, 0.1, 0.15, 0.2, 0.22, 0.28]
    subs = [[0, 1, 2], [2, 3, 4], [4, 5, 0], [1, 3, 5]]
    dists = [[true[i] / sum(true[j] for j in S) for i in S] for S in subs]
    w, steps, delta = jb.luce_fit(6, subs, dists)
    assert max(abs(a - b) for a, b in zip(w, true)) < 1e-9 and delta < 1e-12


def test_chunk_subsets_sizes():
    for n in (27, 40, 60, 90, 255):
        t = jb.chunk_subsets(n, "tournament", 26)
        p = jb.chunk_subsets(n, "pairwise", 26)
        assert len(t) == math.ceil(n / 26) and all(len(s) <= 26 for s in t + p)
        assert sorted(i for s in t for i in s) == list(range(n))
        m = math.ceil(n / 13)
        assert len(p) == m * (m - 1) // 2 and set(i for s in p for i in s) == set(range(n))
    assert jb.chunk_subsets(20, "pairwise", 26) == [list(range(20))]
    with pytest.raises(QuestionError):
        jb.chunk_subsets(27, "none", 26)


def test_default_backend_body_unchanged(server):
    url, fake = server
    b = jb.LLMJudgeBackend(url, "m", permutations="reverse")
    body = b.body([{"role": "user", "content": "x"}])
    assert list(body) == ["model", "messages", "max_tokens", "temperature", "logprobs", "top_logprobs", "seed",
                          "chat_template_kwargs"] and body["top_logprobs"] == 20
    r = b.ask({"s": 1}, {"q": choice_q(5)}, tag="t")
    assert type(r) is JevReply and "llm_calls" not in r.record() and fake.tokenize_calls == 0
    assert set(b.stats()) == set(jb.JudgeMeter.KEYS) - {"letter_mass_sum"} | {"letter_mass_mean", "by_tag"}
    with pytest.raises(QuestionError):
        b.ask({"s": 1}, {"q": choice_q(27)})


def test_label_tokens_and_readout(server):
    url, fake = server
    b = jb.LLMJudgeBackend(url, "m", permutations="reverse", readout="label_ids")
    lab = b.label_tokens()
    assert lab["ids"] == [LID[c] for c in LET] and lab["texts"] == list(LET) and lab["tail"] == []
    q = choice_q(7)
    r, det = b.ask_detailed({"s": 1}, {"q": q, "y": {"type": "noul", "instructions": "Is it?"}}, tag="t")
    p = [r.answers["q"]["probabilities"][k] for k in q["criteria"]]
    assert max(abs(a - b_) for a, b_ in zip(p, full_luce(q))) < 1e-12
    bodies = [c for c in fake.chats]
    assert all("top_logprobs" not in c and c["logprob_token_ids"] == [LID[x] for x in LET[:len(OPT.findall(
        c["messages"][-1]["content"].split("Options:\n", 1)[1]))]] for c in bodies)
    assert isinstance(r, jb.LLMReply) and r.record()["llm_calls"] == 4 == len(bodies)
    st = b.stats()
    assert st["argmax_not_label"] == 0 and st["low_letter_mass"] == 0 and st["calls"] == 4


def test_label_check_fails_on_a_two_token_letter(server):
    url, fake = server
    fake.split_letter = "Q"
    b = jb.LLMJudgeBackend(url, "m", readout="label_ids")
    with pytest.raises(jb.LLMJudgeError, match="not one distinct token"):
        b.label_tokens()


@pytest.mark.parametrize("chunking", ["tournament", "pairwise"])
@pytest.mark.parametrize("n", [27, 60, 90])
def test_chunked_equals_full_set_under_luce(server, chunking, n):
    url, fake = server
    b = jb.LLMJudgeBackend(url, "m", permutations="reverse", readout="label_ids", chunking=chunking)
    q = choice_q(n)
    r, det = b.ask_detailed({"s": 1}, {"q": q}, tag="t")
    p = [r.answers["q"]["probabilities"][k] for k in q["criteria"]]
    assert abs(sum(p) - 1) < 1e-9 and max(abs(a - b_) for a, b_ in zip(p, full_luce(q))) < 1e-6
    m_t, m_p = math.ceil(n / 26), math.ceil(n / 13)
    want = 2 * (m_t + 1) if chunking == "tournament" else 2 * m_p * (m_p - 1) // 2
    assert len(fake.chats) == want == r.record()["llm_calls"]
    for c in fake.chats:
        shown = OPT.findall(c["messages"][-1]["content"].split("Options:\n", 1)[1])
        assert 2 <= len(shown) <= 26 and [L for L, _ in shown] == list(LET[:len(shown)])
    d = det["q"]
    assert d["chunking"] == chunking and len(d["subsets"]) == (m_t + 1 if chunking == "tournament" else want // 2)
    assert r.answers["q"]["choice"] == max(q["criteria"], key=weight)
    assert b.stats()["chunked_questions"] == 1


def test_tournament_final_subset_takes_top_of_each_chunk():
    chunks = [[0, 3, 6], [1, 4, 7], [2, 5]]
    dists = [[0.1, 0.7, 0.2], [0.5, 0.25, 0.25], [0.6, 0.4]]
    assert jb.final_subset(chunks, dists, 6) == [1, 2, 3, 4, 5, 6]


def test_position_bias_is_averaged_by_reverse(server):
    url, fake = server
    fake.bias = 3.0
    q = choice_q(40)
    full = jb.LLMJudgeBackend(url, "m", permutations="reverse", readout="label_ids", max_letters=26)
    small = jb.LLMJudgeBackend(url, "m", permutations="reverse", readout="label_ids", chunking="pairwise",
                               max_letters=26)
    p_small = small.ask({"s": 1}, {"q": q}).answers["q"]["probabilities"]
    q26 = choice_q(26)
    p_full = full.ask({"s": 1}, {"q": q26}).answers["q"]["probabilities"]
    assert abs(sum(p_small.values()) - 1) < 1e-9 and abs(sum(p_full.values()) - 1) < 1e-9


def test_none_raises_above_max_letters(server):
    url, _ = server
    b = jb.LLMJudgeBackend(url, "m", readout="label_ids")
    with pytest.raises(QuestionError):
        b.ask({"s": 1}, {"q": choice_q(27)})
    with pytest.raises(ValueError):
        jb.LLMJudgeBackend(url, "m", chunking="bracket")


def test_answer_log_rows_and_file(server, tmp_path):
    url, _ = server
    b = jb.LLMJudgeBackend(url, "m", permutations="reverse", readout="label_ids", chunking="tournament")
    log = jb.AnswerLog(b)
    assert log.name == b.name and log.orders(3) == b.orders(3)
    log.ask({"s": 1}, {"a": choice_q(5), "b": choice_q(30, "z")}, tag="t1")
    log.ask({"s": 2}, {"c": {"type": "noul", "instructions": "Is it?"}}, tag="t2")
    info = log.write(tmp_path / "x" / "e.jsonl.gz")
    rows = [json.loads(x) for x in gzip.open(info["path"], "rt")]
    assert [r["tag"] for r in rows] == ["t1", "t2"] and rows[0]["state"] == {"s": 1} and "questions" in rows[0]
    a, z = rows[0]["answers"]["a"], rows[0]["answers"]["b"]
    assert len(a["calls"]) == 2 and "subsets" not in a and len(z["subsets"]) == 3 and len(z["calls"]) == 6
    assert abs(sum(z["p"]) - 1) < 1e-9 and info["llm_calls"] == 2 + 6 + 2 and info["chunked_questions"] == 1
    assert info["md5"] == hashlib.md5(Path(info["path"]).read_bytes()).hexdigest()


def _fake_backends():
    from ps2.realize import open_values as OV

    class R:
        @staticmethod
        def objects(q, types, size_cm, k):
            return [{"uid": f"fake_{types[0]}_{i}", "score": 0.5} for i in range(k)]

    class M:
        @staticmethod
        def surfaces(text, use, k=1):
            return [{"acg": "acg:Wood001"}]

        @staticmethod
        def colour(text):
            return "#808080"

    OV.BACKENDS.update(retrieve=R, materials=M)
    return OV


def _episode(m, x, schema):
    from ps2 import bench
    from ps2.methods.base import validate_plan
    m.reset(bench.public_view(x), json.loads(json.dumps(schema)), 0)
    for k in range(1, 4):
        p = m.propose(k)
        validate_plan(p, schema)
        m.observe(k, json.loads(json.dumps(p)), "I would like warmer colours and less clutter.", 5)
    validate_plan(m.propose(4), schema)


@pytest.mark.parametrize("variant", ["label", "v4o"])
def test_editor_b1_llm_backbone(server, tmp_path, monkeypatch, variant):
    import test_editor_b1 as T
    from ps2 import bench
    from ps2.editor_b1 import EditorB1Method
    from ps2 import b1_candidates as B
    url, fake = server
    OV = _fake_backends()
    real = B.attach

    monkeypatch.setattr(B, "attach", lambda comps, probs, rule: real(
        comps, [{**{k: 0.0 for k in p}, max((k for k in p if k != "none"), key=p.get): 0.9} for p in probs], rule))
    try:
        x, ver, raw = T._instance("explicit")
        schema = bench.load_schema(x["room_type"], version=ver)
        monkeypatch.setenv("PS2_RUN_DIR", str(tmp_path / "run"))
        kw = {"base_url": url, "model": "m", "permutations": "reverse", "readout": "label_ids", "chunking": "tournament",
              "max_workers": 4}
        vkw = {} if variant == "label" else {"option_text": "drawn", "critique_candidates": True, "critique_wanted": True}
        m = EditorB1Method(K=3, cache_dir=str(tmp_path / "run" / "b1_cache"), backbone="openai", backbone_kw=kw,
                           answer_log=True, gemma_fn=lambda msgs, s: T.Reply(raw), **vkw)
        _episode(m, x, schema)
        st, tr = m.stats(), m.trace()
        recs = [r for rd in tr["engine_log"]["rounds"] for r in rd["jev"]]
        assert st.jev_requests == 0 and all("llm_calls" in r for r in recs)
        assert st.llm_calls == len(fake.chats) + 1 == sum(r["llm_calls"] for r in recs) + 1
        assert st.extra["backbone_stats"]["llm_calls"] == len(fake.chats)
        assert st.llm_input_tokens == sum(r["input_tokens"] for r in recs) + 1
        bbk = tr["backbone"]
        assert bbk["readout"] == "label_ids" and bbk["chunking"] == "tournament" and bbk["label_ids"]["texts"] == list(LET)
        info = tr["bb"]["answer_log"]
        rows = [json.loads(z) for z in gzip.open(info["path"], "rt")]
        assert len(rows) == len(recs) and [r["body_sha256"] for r in rows] == [r["body_sha256"] for r in recs]
        assert Path(info["path"]).parent.parent == tmp_path / "run" / "bb_answers"
        tags = {r["tag"] for r in rows}
        assert {"ps2.b1_map", "ps2.prior_stated", "ps2.prior_v4", "ps2.crit", "ps2.reinfer", "ps2.b1_ov"} <= tags, tags
        assert m.trace()["bb"]["answer_log"] == info
    finally:
        OV.BACKENDS.clear()


def test_editor_b1_empty_episode_counts_backbone(server, tmp_path, monkeypatch):
    import test_editor_b1 as T
    from ps2 import b1_candidates as B, bench
    from ps2.editor_b1 import EditorB1Method
    url, fake = server
    x, ver, raw = T._instance("explicit")
    schema = bench.load_schema(x["room_type"], version=ver)
    monkeypatch.setattr(B, "attach", lambda comps, probs, rule: {c: [] for c in comps})
    kw = {"base_url": url, "model": "m", "permutations": "reverse", "readout": "label_ids", "chunking": "tournament"}
    m = EditorB1Method(K=3, cache_dir=str(tmp_path), backbone="openai", backbone_kw=kw,
                       gemma_fn=lambda msgs, s: T.Reply(raw))
    _episode(m, x, schema)
    st = m.stats()
    assert m.empty and st.jev_requests == 0 and st.llm_calls == len(fake.chats) + 1 and len(fake.chats) > 0
    assert m.trace()["backbone"]["readout"] == "label_ids"


def test_editor_b1_argument_errors(tmp_path):
    from ps2.editor_b1 import EditorB1Method
    with pytest.raises(ValueError):
        EditorB1Method(K=3, cache_dir=str(tmp_path), answer_log=True)
    with pytest.raises(ValueError):
        EditorB1Method(K=3, cache_dir=str(tmp_path), backbone_kw={"permutations": "none"})
    with pytest.raises(ValueError):
        EditorB1Method(K=3, cache_dir=str(tmp_path), backbone="openai", backbone_kw={"base_url": "http://x", "model": "m"},
                       client=object())
    m = EditorB1Method(K=3, cache_dir=str(tmp_path))
    assert m.backbone == "jev" and m._alog is None and not m.answer_log
