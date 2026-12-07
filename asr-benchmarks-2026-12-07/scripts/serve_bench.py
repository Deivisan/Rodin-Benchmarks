#!/usr/bin/env python3
"""Servidor local do benchmark Nemotron/WebGPU.

- Serve o clone do runtime (docroot) em http://127.0.0.1:8000 (origem segura p/ WebGPU)
- /audio/<arquivo> -> corpus em asr-benchmarks-2026-12-07/audio/
- POST /report (JSON) -> append em raw-logs/nemotron-webgpu-events.jsonl
Uso: python3 scripts/serve_bench.py [--port 8000]
"""
import argparse
import json
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CLONE = Path.home() / "nemotron-asr-webgpu"
EVENTS = BASE / "raw-logs" / "nemotron-webgpu-events.jsonl"


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(CLONE), **kw)

    def do_GET(self):
        if self.path.startswith("/audio/"):
            nome = Path(self.path.split("?")[0]).name
            alvo = BASE / "audio" / nome
            if not alvo.exists():
                self.send_error(404, "audio nao encontrado")
                return
            self.path = "/" + nome
            SimpleHTTPRequestHandler.do_GET(self) if False else None
            dados = alvo.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)
            return
        super().do_GET()

    def do_POST(self):
        if self.path.split("?")[0] != "/report":
            self.send_error(404)
            return
        tam = int(self.headers.get("Content-Length") or 0)
        corpo = self.rfile.read(tam)
        EVENTS.parent.mkdir(parents=True, exist_ok=True)
        with EVENTS.open("a", encoding="utf-8") as f:
            f.write(corpo.decode("utf-8", "replace").strip() + "\n")
            f.flush()
        print(f"[{datetime.now(timezone.utc).isoformat()}] report: {corpo[:180]!r}", flush=True)
        self.send_response(204)
        self.end_headers()

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    # harness versionado servido na raiz do clone (copia local)
    (CLONE / "bench.html").write_text((BASE / "scripts" / "bench-nemotron.html").read_text(encoding="utf-8"), encoding="utf-8")
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"servindo {CLONE} em http://127.0.0.1:{args.port} (eventos: {EVENTS})", flush=True)
    srv.serve_forever()
