import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from ps2 import jev

QS = {"q": {"type": "choice", "instructions": "Pick one option.", "criteria": {"a": "first", "b": "second"}}}


class _Handler(BaseHTTPRequestHandler):
    seen: list = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        _Handler.seen.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
        answers = {q: {"type": "choice", "choice": next(iter(v["criteria"])), "confidence": 1.0,
                       "probabilities": {c: 1.0 / len(v["criteria"]) for c in v["criteria"]}}
                   for q, v in body["questions"].items()}
        out = json.dumps({"model": body["model"], "answers": answers, "usage": {"input_tokens": 7}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


@pytest.fixture()
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    _Handler.seen.clear()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_direct_mode_sends_api_key(server, monkeypatch):
    monkeypatch.setattr(jev, "API_URL", server)
    c = jev.JevClient(url="", api_key="test-key")
    r = c.ask({"room": "living room"}, QS, tag="t")
    path, headers, body = _Handler.seen[-1]
    assert path == "/v1/systemone"
    assert headers["authorization"] == "Bearer test-key"
    assert jev.TOKEN_HEADER.lower() not in headers and jev.TAG_HEADER.lower() not in headers
    assert jev.IMAGES_HEADER.lower() not in headers
    assert body["model"] == jev.MODEL and r.answers["q"]["choice"] == "a" and r.input_tokens == 7


def test_direct_mode_sets_image_header(server, monkeypatch):
    from PIL import Image

    monkeypatch.setattr(jev, "API_URL", server)
    ref, asset, _ = jev.image_asset(Image.new("RGB", (300, 300), (200, 180, 160)))
    c = jev.JevClient(url="", api_key="test-key")
    c.ask({"image": ref}, QS, tag="t", assets={ref: asset})
    assert _Handler.seen[-1][1][jev.IMAGES_HEADER.lower()] == "true"


def test_direct_mode_needs_a_key(monkeypatch):
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    with pytest.raises(jev.JevError):
        jev.JevClient(url="")


def test_relay_mode_sends_token(server, tmp_path):
    tok = tmp_path / "token"
    tok.write_text("relay-token\n")
    c = jev.JevClient(url=server, token_file=tok)
    c.ask({"room": "living room"}, QS, tag="t")
    _, headers, _ = _Handler.seen[-1]
    assert headers[jev.TOKEN_HEADER.lower()] == "relay-token" and headers[jev.TAG_HEADER.lower()] == "t"
    assert "authorization" not in headers
