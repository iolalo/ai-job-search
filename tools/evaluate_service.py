#!/usr/bin/env python3
"""Evaluacion a pedido de un aviso (la usa el bot de Telegram del Personal Hub).

POST /evaluate {"url": "..."} con header X-Token -> mismo pipeline que el
ranking diario (fetch del aviso, rubrica, Codex, rank_state apply con los
mismos pesos y vetos). El aviso queda en seen_jobs.json como "ranked", asi que
el resumen diario no lo vuelve a mandar.

Codex corre en el host (login de ChatGPT en /root/.codex) y el bot en un
contenedor: por eso esto es un servicio aparte, escuchando solo en el gateway
de la red de Docker del Hub, no en la LAN.

Respuestas:
  {"status": "scored", "title", "company", "url", "score", "verdict", "vetoed",
   "location_verdict", "language_gate", "language_note", "strengths", "gaps", "apply_id"}
  {"status": "expired"} | {"status": "unreadable", "reason": "..."}

Uso: python3 tools/evaluate_service.py --host 172.18.0.1 --port 9092
"""
import argparse
import hmac
import json
import sys
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import job_key  # noqa: E402
import rank_state  # noqa: E402
from daily_digest import HUB_ENV, read_env  # noqa: E402
from daily_rank import fetch_detail, rank_keys  # noqa: E402
from daily_scrape import linkedin_id, portal_of  # noqa: E402

LOCK = threading.Lock()  # una evaluacion a la vez: seen_jobs.json y la cuota de Codex


def canonical_url(url):
    job_id = linkedin_id(url)
    if portal_of(url) == "linkedin" and job_id:
        return "https://www.linkedin.com/jobs/view/%s" % job_id
    return url.split("#")[0]


def evaluate(url, state=rank_state.STATE):
    url = canonical_url(url.strip())
    job_id = linkedin_id(url)
    if not job_id or not ("linkedin.com" in url or "computrabajo." in url):  # Bumeran: bloqueado
        return {"status": "unreadable", "reason": "solo puedo leer avisos de LinkedIn y Computrabajo"}

    with LOCK:
        doc, seen = rank_state.load_state(state)
        key = next((k for k, e in seen.items() if linkedin_id(e.get("url")) == job_id), None)
        if key is None:
            try:
                detail = fetch_detail(url)
            except Exception as exc:
                return {"status": "unreadable", "reason": "no pude bajar el aviso (%s)" % str(exc)[:120]}
            if detail.get("isActive") is False:
                return {"status": "expired"}
            key = job_key.make_key(detail.get("company") or "", detail.get("title") or "", url)
            seen[key] = {
                "title": detail.get("title"), "company": detail.get("company"), "url": url,
                "location": detail.get("location"), "first_seen": date.today().isoformat(),
                "posted_date": None, "deadline": None, "fit": "high", "status": "new",
                "portal": "linkedin-search" if portal_of(url) == "linkedin" else portal_of(url),
                "source": "telegram",
            }
            rank_state.save_state(state, doc)

        report = rank_keys([key], state)

    if report.get("expired"):
        return {"status": "expired"}
    if report.get("fetch_errors"):
        return {"status": "unreadable", "reason": "no pude bajar el aviso (%s)" % report["fetch_errors"][0]["error"][:120]}
    for vetoed, rows in ((False, report.get("ranked", [])), (True, report.get("vetoed", []))):
        for row in rows:
            if row["key"] == key:
                return dict(row, status="scored", vetoed=vetoed, apply_id=job_id)
    return {"status": "unreadable", "reason": "Codex no devolvio puntaje"}


class Handler(BaseHTTPRequestHandler):
    token = None

    def _send(self, code, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/evaluate":
            return self._send(404, {"error": "not found"})
        if not hmac.compare_digest(self.headers.get("X-Token", ""), self.token):
            return self._send(401, {"error": "token"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            url = body["url"]
        except (ValueError, KeyError):
            return self._send(400, {"error": "falta url"})
        try:
            self._send(200, evaluate(url))
        except Exception as exc:
            self.log_error("evaluate fallo: %s", exc)
            self._send(500, {"error": str(exc)[:300]})


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", required=True, help="gateway de la red de Docker del Hub (no 0.0.0.0)")
    ap.add_argument("--port", type=int, default=9092)
    ap.add_argument("--env", type=Path, default=HUB_ENV)
    args = ap.parse_args()
    Handler.token = read_env(args.env).get("EVALUATE_TOKEN") or sys.exit("Falta EVALUATE_TOKEN en %s" % args.env)
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    sys.exit(main())
